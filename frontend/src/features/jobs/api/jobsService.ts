import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';
import { DEFAULT_PAGE_SIZE } from '@/lib/pagination';

import type { Job, JobCreateInput, JobList, JobListQuery, JobUpdatePatch } from '../types';

type RequestOptions = { signal?: AbortSignal };

function toQueryString({ search, status, page, page_size }: JobListQuery): string {
  const params = new URLSearchParams();
  if (search) params.set('search', search);
  if (status) params.set('status', status);
  params.set('page', String(page ?? 1));
  params.set('page_size', String(page_size ?? DEFAULT_PAGE_SIZE));
  return params.toString();
}

// One function for each endpoint.
export const jobsService = {
  list: (query: JobListQuery, options?: RequestOptions) =>
    api.get<JobList>(`${urls.JOBS.LIST}?${toQueryString(query)}`, options),
  detail: (id: string, options?: RequestOptions) => api.get<Job>(urls.JOBS.DETAIL(id), options),
  create: (input: JobCreateInput) => api.post<Job>(urls.JOBS.CREATE, input),
  update: (id: string, patch: JobUpdatePatch) => api.patch<Job>(urls.JOBS.UPDATE(id), patch),
};
