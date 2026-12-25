import { useQueryClient } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

/** Everything that shows a plan or records that one changed. */
export function useInvalidatePlans() {
  const queryClient = useQueryClient();
  const keys = [PLATFORM_KEYS.plans, PLATFORM_KEYS.organisations, PLATFORM_KEYS.overview, PLATFORM_KEYS.audit];
  return () => Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}
