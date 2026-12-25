import { queryOptions, useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

/** The plan every organisation starts on. The API keeps it free, public and active. */
export const FREE_PLAN_CODE = 'free';

/** One plan of `GET /plans`, which needs no login. Money is in paise. */
export type PublicPlan = {
  code: string;
  name: string;
  description: string;
  price_minor: number;
  currency: string;
  included_credits: number;
  valid_days: number | null;
  /** 0 when no GST is charged. */
  tax_percent: number;
  tax_minor: number;
  total_minor: number;
};

/** Shared: the register page names the free credits, and the owner's Payments pages sell the other plans. */
export const publicPlanQueries = {
  list: () =>
    queryOptions({
      queryKey: ['public-plans'],
      queryFn: ({ signal }) => api.get<{ items: PublicPlan[] }>(urls.BILLING.PLANS, { signal }),
    }),
};

/** For the landing page. The plans rarely change, so coming back to the page does not load them again. */
export const usePublicPlans = () => useQuery({ ...publicPlanQueries.list(), staleTime: 5 * 60_000 });

/** "90 days", or "No end date". */
export const formatValidity = (days: number | null) =>
  days === null ? 'No end date' : `${days} ${days === 1 ? 'day' : 'days'}`;
