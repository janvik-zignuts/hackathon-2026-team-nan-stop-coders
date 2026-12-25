import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { PlatformOverview } from '../types';

export const overviewService = {
  get: (options?: { signal?: AbortSignal }) => api.get<PlatformOverview>(urls.PLATFORM.OVERVIEW, options),
};
