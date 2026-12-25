import { api } from '@/lib/api/client';
import { ApiError } from '@/lib/api/errors';
import { urls } from '@/lib/api/urls';

import type {
  BackgroundJobStatus,
  CandidateBulkInput,
  CandidateBulkResult,
  CandidateCreateInput,
  CandidateListQuery,
  CandidateListResponse,
  CandidateProfile,
  CandidateUpdateInput,
  FileLink,
  ImportResult,
  ImportRow,
  ImportRowResult,
  JobOption,
  JobSkills,
  Reading,
  ReadingPreview,
  ReadResumeInput,
  ResumeMatch,
  SkippedImportRow,
} from '../types';

type RequestOptions = { signal?: AbortSignal };

/** For sending or loading a whole file. */
const FILE_TIMEOUT_MS = 60_000;
const READING_IS_SLOW_MS = 30_000;
/** A failed try is repeated by the server, so a slow reading may still succeed. */
const STOP_READING_MS = 15 * 60_000;
const MATCH_POLL_MS = 3_000;
const STOP_FOLLOWING_MATCH_MS = 120_000;
const JOBS_PER_PAGE = 100;
/** The most rows the API takes in one request. */
const IMPORT_BATCH = 1000;

/** Rejects as soon as the signal aborts. */
const wait = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const stop = () => {
      clearTimeout(timer);
      reject(signal?.reason);
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', stop);
      resolve();
    }, ms);
    if (signal?.aborted) stop();
    else signal?.addEventListener('abort', stop, { once: true });
  });

/** A lost connection or a busy server. Asking again may work. */
const isTemporary = (error: unknown) => error instanceof ApiError && (error.status === 0 || error.status >= 500);

/** Uploads the file. The AI reads it later, and nobody is added yet. */
async function uploadResume(file: File, options?: RequestOptions): Promise<string> {
  const body = new FormData();
  body.append('file', file);
  const { reading_id } = await api.post<{ reading_id: string }>(urls.RESUME_READINGS.CREATE, body, {
    ...options,
    timeoutMs: FILE_TIMEOUT_MS,
  });
  return reading_id;
}

const toImportBody = (rows: readonly ImportRow[]) => ({
  rows: rows.map(({ name, email, job, phone, city, experience, role, company, notice, skills }) => ({
    name,
    email,
    job,
    phone,
    city,
    experience,
    current_role: role,
    current_company: company,
    can_start_in: notice,
    skills,
  })),
});

function toBatches(rows: readonly ImportRow[]): ImportRow[][] {
  const batches: ImportRow[][] = [];
  for (let start = 0; start < rows.length; start += IMPORT_BATCH) batches.push(rows.slice(start, start + IMPORT_BATCH));
  return batches;
}

export const candidatesService = {
  list: (
    { search, job_id, campaign_id, type, stage, include_closed, sort, page, page_size }: CandidateListQuery,
    options?: RequestOptions,
  ) => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (job_id) params.set('job_id', job_id);
    if (campaign_id) params.set('campaign_id', campaign_id);
    if (type) params.set('type', type);
    if (stage) params.set('stage', stage);
    if (include_closed) params.set('include_closed', 'true');
    params.set('sort', sort ?? 'newest');
    if (page) params.set('page', String(page));
    if (page_size) params.set('page_size', String(page_size));
    return api.get<CandidateListResponse>(`${urls.CANDIDATES.LIST}?${params}`, options);
  },

  detail: (id: string, options?: RequestOptions) => api.get<CandidateProfile>(urls.CANDIDATES.DETAIL(id), options),
  create: (input: CandidateCreateInput) => api.post<CandidateProfile>(urls.CANDIDATES.CREATE, input),
  /** Adds each person who can be added. The answer says why the others were not. */
  createMany: (input: CandidateBulkInput) =>
    api.post<CandidateBulkResult>(urls.CANDIDATES.BULK, input, { timeoutMs: FILE_TIMEOUT_MS }),
  update: (id: string, patch: CandidateUpdateInput) => api.patch<CandidateProfile>(urls.CANDIDATES.UPDATE(id), patch),

  /** Every job that takes candidates. */
  openJobs: async (options?: RequestOptions): Promise<JobOption[]> => {
    const jobs: JobOption[] = [];
    for (let page = 1; ; page += 1) {
      const params = new URLSearchParams({ status: 'active', page: String(page), page_size: String(JOBS_PER_PAGE) });
      const { items, total } = await api.get<{ items: JobOption[]; total: number }>(
        `${urls.JOBS.LIST}?${params}`,
        options,
      );
      jobs.push(...items.map(({ id, title }) => ({ id, title })));
      if (!items.length || jobs.length >= total) return jobs;
    }
  },

  jobSkills: async (id: string, options?: RequestOptions): Promise<JobSkills> => {
    const { title, skills } = await api.get<Pick<JobSkills, 'title' | 'skills'>>(urls.JOBS.DETAIL(id), options);
    return { id, title, skills: skills.map(({ name, need }) => ({ name, need })) };
  },

  uploadResume,

  /** Uploads the file, then asks until the AI has read it: often at first, then less. Nobody is added yet. */
  readResume: async ({ file, signal, onSlow }: ReadResumeInput): Promise<Reading> => {
    const readingId = await uploadResume(file, { signal });
    const startedAt = Date.now();
    let isSlow = false;
    for (let waited = 0; waited < STOP_READING_MS; waited = Date.now() - startedAt) {
      if (!isSlow && waited >= READING_IS_SLOW_MS) {
        isSlow = true;
        onSlow();
      }
      await wait(waited < READING_IS_SLOW_MS ? 2_000 : waited < 120_000 ? 5_000 : 15_000, signal);
      try {
        const reading = await api.get<Reading>(urls.RESUME_READINGS.DETAIL(readingId), { signal });
        if (reading.status !== 'waiting') return reading;
      } catch (error) {
        // The file is already uploaded, so a short problem must not lose it.
        if (!isTemporary(error)) throw error;
      }
    }
    throw new Error('The resume is still not read. Add a profile link and type the details, or try again later.');
  },

  /** Several readings with one request, 50 at most. Ones that are not found are left out. */
  readings: async (ids: readonly string[], options?: RequestOptions): Promise<Reading[]> => {
    const params = new URLSearchParams(ids.map((id) => ['ids', id]));
    const { items } = await api.get<{ items: Reading[] }>(`${urls.RESUME_READINGS.LIST}?${params}`, options);
    return items;
  },

  /** The server records who opened which file, so ask only for a file that is on the screen. */
  readingPreview: (id: string, options?: RequestOptions) =>
    api.get<ReadingPreview>(urls.RESUME_READINGS.PREVIEW(id), options),

  resumeMatch: (id: string, options?: RequestOptions) => api.get<ResumeMatch>(urls.APPLICATIONS.RESUME(id), options),
  /**
   * Compares the resume with the job again, and waits for the answer. The old result is gone at once.
   * `onStatus` gets the status of the work each time the server is asked.
   */
  matchAgain: async (id: string, onStatus: (status: BackgroundJobStatus) => void): Promise<void> => {
    const { job_id, status: firstStatus } = await api.post<{ job_id: string; status: BackgroundJobStatus }>(
      urls.APPLICATIONS.RESUME_MATCH(id),
    );
    onStatus(firstStatus);
    const stopAt = Date.now() + STOP_FOLLOWING_MATCH_MS;
    while (Date.now() < stopAt) {
      await wait(MATCH_POLL_MS);
      try {
        const { status } = await api.get<{ status: BackgroundJobStatus }>(urls.BACKGROUND_JOBS.DETAIL(job_id));
        onStatus(status);
        if (status === 'done' || status === 'failed') return;
      } catch (error) {
        // The match has started. The saved result, read after this, says how it ended.
        if (!isTemporary(error)) return;
      }
    }
  },
  /**
   * The link always downloads, so the content is loaded here to show it on the page. `null` when that is not possible:
   * a Word file, or a file storage that does not allow it.
   */
  resumePdf: async (id: string): Promise<Blob | null> => {
    const { url } = await api.get<FileLink>(urls.APPLICATIONS.RESUME_LINK(id));
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(FILE_TIMEOUT_MS) });
      const isPdf = response.ok && response.headers.get('content-type')?.startsWith('application/pdf');
      return isPdf ? new Blob([await response.arrayBuffer()], { type: 'application/pdf' }) : null;
    } catch {
      return null;
    }
  },

  /** Saves nothing. The answer has one result for each row, in the same order. */
  checkImport: async (rows: readonly ImportRow[], options?: RequestOptions): Promise<ImportRowResult[]> => {
    const results: ImportRowResult[] = [];
    for (const batch of toBatches(rows)) {
      const { rows: checked } = await api.post<{ rows: ImportRowResult[] }>(
        urls.CANDIDATES.IMPORT_CHECK,
        toImportBody(batch),
        { ...options, timeoutMs: FILE_TIMEOUT_MS },
      );
      results.push(...checked);
    }
    return results;
  },

  /** The API checks the rows again, and leaves out the ones that are no longer ready. */
  importRows: async (rows: readonly ImportRow[]): Promise<ImportResult> => {
    const result: ImportResult = { added: 0, skipped: [] };
    for (const batch of toBatches(rows)) {
      const { added, skipped_rows } = await api.post<{ added: number; skipped_rows: SkippedImportRow[] }>(
        urls.CANDIDATES.IMPORT_CONFIRM,
        toImportBody(batch),
        { timeoutMs: FILE_TIMEOUT_MS },
      );
      result.added += added;
      result.skipped.push(...skipped_rows.map(({ name, email, problems }) => ({ name, email, problems })));
    }
    return result;
  },
};
