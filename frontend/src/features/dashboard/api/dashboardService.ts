import { DEMO_DASHBOARD } from '@/constants/demo/dashboard';
import { demoResponse } from '@/lib/demo/demoResponse';

import type { DashboardSummary } from '../types';

type RequestOptions = { signal?: AbortSignal };

// Demo data until the API is ready.
export const dashboardService = {
  summary: (options?: RequestOptions): Promise<DashboardSummary> => demoResponse(DEMO_DASHBOARD, options),
};
