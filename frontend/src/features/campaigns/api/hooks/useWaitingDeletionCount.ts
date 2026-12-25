import { useQuery } from '@tanstack/react-query';

import { useAuth } from '@/lib/auth/useAuth';
import { DEFAULT_PAGE_SIZE } from '@/lib/pagination';

import { reviewQueries } from '../reviewQueries';

/** How many people wait for their data to be deleted. Only the owner may ask the API, so others get no number. */
export function useWaitingDeletionCount() {
  const { session } = useAuth();
  return useQuery({
    // The same first page as the "Deletion requests" list, so the two share one request.
    ...reviewQueries.deletionRequests({ status: 'asked', page: 1, page_size: DEFAULT_PAGE_SIZE }),
    enabled: !!session?.is_owner,
    select: ({ total }) => total,
  });
}
