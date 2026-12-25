import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { DashboardSummary } from '../types';

type RequestOptions = { signal?: AbortSignal };

export const dashboardService = {
  summary: (options?: RequestOptions) => api.get<DashboardSummary>(urls.ANALYTICS.DASHBOARD, options),
};
