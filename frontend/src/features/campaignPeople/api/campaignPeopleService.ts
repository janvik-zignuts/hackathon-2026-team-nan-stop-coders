import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';

import type {
  Board,
  BoardQuery,
  BulkDecisionInput,
  BulkDecisionResult,
  CampaignExport,
  CampaignResults,
  PeoplePage,
  PeopleQuery,
  ResultsQuery,
  ResumeBatchResult,
  ResumeUploadResult,
  UploadCheck,
  UploadInput,
  UploadResult,
} from '../types';

type RequestOptions = { signal?: AbortSignal };

/** For a long list, or for sending files. */
const LIST_TIMEOUT_MS = 60_000;
const FILES_TIMEOUT_MS = 180_000;
/** The API takes no more in one request. */
const FILES_PER_REQUEST = 20;

export const campaignPeopleService = {
  list: (campaignId: string, query: PeopleQuery, options?: RequestOptions) =>
    api.get<PeoplePage>(`${urls.CAMPAIGNS.APPLICATIONS(campaignId)}${toQuery(query)}`, options),
  board: (campaignId: string, query: BoardQuery, options?: RequestOptions) =>
    api.get<Board>(`${urls.CAMPAIGNS.BOARD(campaignId)}${toQuery(query)}`, options),

  /** Each person is handled separately, so read every item of the answer. */
  decide: (campaignId: string, input: BulkDecisionInput) =>
    api.post<BulkDecisionResult>(urls.CAMPAIGNS.BULK_DECISION(campaignId), input, { timeoutMs: LIST_TIMEOUT_MS }),

  /** Adds nobody. */
  checkList: (campaignId: string, input: UploadInput) =>
    api.post<UploadCheck>(urls.CAMPAIGNS.UPLOADS(campaignId), input, { timeoutMs: LIST_TIMEOUT_MS }),
  /** Adds the good rows, and emails a personal link to each new person. */
  addList: (campaignId: string, input: UploadInput) =>
    api.post<UploadResult>(urls.CAMPAIGNS.CONFIRM_UPLOADS(campaignId), input, { timeoutMs: LIST_TIMEOUT_MS }),

  /** Sends 20 files at a time. A failed request stops the rest, but keeps what was already saved. */
  uploadResumes: async (
    campaignId: string,
    files: readonly File[],
    onProgress: (sent: number) => void,
  ): Promise<ResumeBatchResult> => {
    const result: ResumeBatchResult = { files: [], unsent: [], problem: '' };
    for (let start = 0; start < files.length; start += FILES_PER_REQUEST) {
      const body = new FormData();
      for (const file of files.slice(start, start + FILES_PER_REQUEST)) body.append('files', file);
      try {
        const answer = await api.post<ResumeUploadResult>(urls.CAMPAIGNS.RESUMES(campaignId), body, {
          timeoutMs: FILES_TIMEOUT_MS,
        });
        result.files.push(...answer.files);
        onProgress(Math.min(start + FILES_PER_REQUEST, files.length));
      } catch (error) {
        result.unsent = files.slice(start);
        result.problem = error instanceof Error ? error.message : 'Something went wrong. Please try again.';
        break;
      }
    }
    return result;
  },

  /** The server records every export. */
  exportCsv: (campaignId: string) => api.get<CampaignExport>(urls.CAMPAIGNS.EXPORT(campaignId), { timeoutMs: 60_000 }),

  results: (campaignId: string, { from, to, job_id }: ResultsQuery, options?: RequestOptions) =>
    api.get<CampaignResults>(`${urls.ANALYTICS.CAMPAIGN(campaignId)}${toQuery({ from, to, job_id })}`, options),
};
