import { useQuery } from '@tanstack/react-query';

import { platformPlanQueries } from '@/lib/platform/plans';

export const usePlanOptions = () => useQuery(platformPlanQueries.list());
