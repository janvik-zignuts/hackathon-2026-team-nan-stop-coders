import { useMutation, useQueryClient } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { platformUserQueries } from '../platformUsersQueries';
import { platformUsersService } from '../platformUsersService';

export function useSetUserActive() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      isActive ? platformUsersService.activate(id) : platformUsersService.deactivate(id),
    onSuccess: (user) => queryClient.setQueryData(platformUserQueries.detail(user.id).queryKey, user),
    // Also after a failure: a 404 or 409 means that what is on screen is out of date.
    onSettled: () =>
      Promise.all(
        [PLATFORM_KEYS.users, PLATFORM_KEYS.audit, PLATFORM_KEYS.overview, PLATFORM_KEYS.organisations].map(
          (queryKey) => queryClient.invalidateQueries({ queryKey }),
        ),
      ),
  });
}
