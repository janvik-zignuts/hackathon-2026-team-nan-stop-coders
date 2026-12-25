import { useQuery } from '@tanstack/react-query';

import { usePermissions } from '@/lib/rbac/usePermissions';

import { dashboardQueries } from '../dashboardQueries';

/** Not asked for people whom the API would refuse, such as interviewers. */
export function useJobOptions() {
  const { can } = usePermissions();
  return useQuery({ ...dashboardQueries.jobs(), enabled: can('campaigns.read') || can('candidates.read') });
}
