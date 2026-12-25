import { api } from '@/lib/api/client';
import { notConnected } from '@/lib/api/notConnected';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paged } from '@/lib/pagination';

import type { JobInput } from '../schema';
import type { DescriptionFile, Job, JobField, JobListItem, JobStatus } from '../types';

type RequestOptions = { signal?: AbortSignal };

export type JobListParams = { status?: JobStatus; page: number; page_size: number };
export type SaveJobVariables = { input: JobInput; status: JobStatus; /** Set when finishing a draft. */ id?: string };

type JobFormService = {
  detail: (id: string, options?: RequestOptions) => Promise<Job>;
  fields: (options?: RequestOptions) => Promise<JobField[]>;
  readDescription: (file: File) => Promise<DescriptionFile>;
  save: (variables: SaveJobVariables) => Promise<Job>;
};

// The form for a new position is not connected yet. Jobs are made in a campaign until then.
const jobFormService: JobFormService = {
  detail: notConnected,
  fields: notConnected,
  readDescription: notConnected,
  save: notConnected,
};

export const jobsService = {
  list: (params: JobListParams, options?: RequestOptions) =>
    api.get<Paged<JobListItem>>(`${urls.JOBS.LIST}${toQuery(params)}`, options),
  ...jobFormService,
};
