import { queryOptions } from '@tanstack/react-query';

import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import { PLATFORM_KEYS } from './queryKeys';

/** One plan of `GET /platform/plans`. Money is in paise. */
export type AdminPlan = {
  id: string;
  code: string;
  name: string;
  description: string;
  price_minor: number;
  currency: string;
  included_credits: number;
  valid_days: number | null;
  is_public: boolean;
  is_active: boolean;
  position: number;
  active_organisations: number;
};

/** Shared: the plans screen lists them, and the organisation screens offer them. */
export const platformPlanQueries = {
  list: () =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.plans],
      queryFn: ({ signal }) => api.get<{ items: AdminPlan[] }>(urls.PLATFORM.PLANS, { signal }),
    }),
};
