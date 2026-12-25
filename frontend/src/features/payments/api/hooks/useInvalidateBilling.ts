import { useQueryClient } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

/** A payment, refund or cancellation also changes credits, plan counts, totals and the history. */
export function useInvalidateBilling() {
  const queryClient = useQueryClient();
  const { billing, overview, organisations, audit, plans } = PLATFORM_KEYS;
  return () =>
    Promise.all(
      [billing, overview, organisations, audit, plans].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    );
}
