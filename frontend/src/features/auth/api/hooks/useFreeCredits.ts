import { useQuery } from '@tanstack/react-query';

import { FREE_PLAN_CODE, publicPlanQueries } from '@/lib/platform/publicPlans';

/** How many credits a new organisation gets. The super admin can change the number. */
export const useFreeCredits = () =>
  useQuery({
    ...publicPlanQueries.list(),
    select: ({ items }) => items.find(({ code }) => code === FREE_PLAN_CODE)?.included_credits,
  });
