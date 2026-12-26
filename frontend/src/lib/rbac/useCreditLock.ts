import { useQuery } from '@tanstack/react-query';

import { useAuth } from '@/lib/auth/useAuth';
import { ownCreditsQuery, type OwnCredits } from '@/lib/platform/ownCredits';

/** Verviq or the bank can add credits while the owner waits, so a locked app asks again. */
const LOCKED_REFETCH_MS = 60_000;

/** Free credits that were never started are offered only on the Payments page. */
const getLockedHref = ({ credits_left, can_use_free_plan }: OwnCredits) => {
  if (credits_left > 0) return null;
  return can_use_free_plan ? '/billing' : '/billing/buy';
};

/**
 * Whether the organisation's pages are locked because it has no credits left. Only the owner is locked: the API
 * tells nobody else the credits, and nobody else can open the page that buys them.
 * A failed request locks nothing, so a billing problem does not close the app.
 */
export function useCreditLock() {
  const { session } = useAuth();
  const isOwner = !!session?.is_owner;
  const { data, isPending, isFetching, isError } = useQuery({
    ...ownCreditsQuery(),
    enabled: isOwner,
    refetchInterval: ({ state }) => (state.data && getLockedHref(state.data) ? LOCKED_REFETCH_MS : false),
  });
  return {
    /** Where a locked page leads, or null when nothing is locked. */
    lockedHref: isOwner && data && !isError ? getLockedHref(data) : null,
    isPending: isOwner && isPending,
    isFetching,
  };
}
