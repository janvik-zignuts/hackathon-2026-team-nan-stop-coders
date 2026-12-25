import { useQuery } from '@tanstack/react-query';

import type { AnalyticsFilters } from '@/lib/analyticsFilters';

import { dashboardQueries } from '../dashboardQueries';

export const useDashboardSummary = (filters: AnalyticsFilters) => useQuery(dashboardQueries.summary(filters));
