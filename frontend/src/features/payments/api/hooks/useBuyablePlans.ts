import { useQuery } from '@tanstack/react-query';

import { publicPlanQueries } from '@/lib/platform/publicPlans';

export const useBuyablePlans = () =>
  useQuery({
    ...publicPlanQueries.list(),
    // Free has nothing to buy.
    select: ({ items }) => items.filter(({ price_minor }) => price_minor > 0),
  });
