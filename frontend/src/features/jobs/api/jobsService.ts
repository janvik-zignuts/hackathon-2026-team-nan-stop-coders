import { DEMO_JOB_FIELDS, DEMO_JOBS } from '@/constants/demo/jobs';
import { ApiError } from '@/lib/api/errors';
import { demoResponse } from '@/lib/demo/demoResponse';

import type { JobInput } from '../schema';
import type { DescriptionFile, Job, JobField, JobStatus } from '../types';

type RequestOptions = { signal?: AbortSignal };

export type SaveJobVariables = { input: JobInput; status: JobStatus; /** Set when finishing a draft. */ id?: string };

// Demo data until the API is ready. Changes last until the page is reloaded.
let jobs = DEMO_JOBS;

export const jobsService = {
  list: (options?: RequestOptions): Promise<Job[]> => demoResponse(jobs, options),

  detail: async (id: string, options?: RequestOptions): Promise<Job> => {
    const job = jobs.find((item) => item.id === id);
    if (!job) throw new ApiError(404, 'This position was not found.');
    return demoResponse(job, options);
  },

  fields: (options?: RequestOptions): Promise<JobField[]> => demoResponse(DEMO_JOB_FIELDS, options),

  /** The demo does not open the file: it answers with its name and a page count. */
  readDescription: (file: File): Promise<DescriptionFile> =>
    demoResponse({ name: file.name, pages: 2 }, { delayMs: 1200 }),

  save: ({ input, status, id }: SaveJobVariables): Promise<Job> => {
    const existing = jobs.find((item) => item.id === id);
    const job: Job = {
      ...input,
      status,
      id: existing?.id ?? crypto.randomUUID(),
      candidateCount: existing?.candidateCount ?? 0,
      completedCount: existing?.completedCount ?? 0,
    };
    jobs = existing ? jobs.map((item) => (item.id === job.id ? job : item)) : [job, ...jobs];
    return demoResponse(job);
  },
};
