import { useQuery } from '@tanstack/react-query';

import { dashboardQueries } from '../dashboardQueries';

export const useDashboardSummary = () => useQuery(dashboardQueries.summary());
