import type { AnalyticsFilters } from '@/lib/analyticsFilters';
import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import { MAX_PAGE_SIZE, type Paged } from '@/lib/pagination';

import type { DashboardSummary, JobOption } from '../types';

type RequestOptions = { signal?: AbortSignal };

export const dashboardService = {
  summary: (filters: AnalyticsFilters, options?: RequestOptions) =>
    api.get<DashboardSummary>(`${urls.ANALYTICS.DASHBOARD}${toQuery(filters)}`, options),
  /** The newest ones, for the filter. */
  jobs: (options?: RequestOptions) =>
    api.get<Paged<JobOption>>(`${urls.JOBS.LIST}${toQuery({ page_size: MAX_PAGE_SIZE })}`, options),
};
