import { useQuery } from '@tanstack/react-query';

import { platformPlanQueries } from '@/lib/platform/plans';

export const usePlans = () => useQuery(platformPlanQueries.list());
