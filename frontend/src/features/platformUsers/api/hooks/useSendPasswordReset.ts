import { useMutation, useQueryClient } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { platformUsersService } from '../platformUsersService';

export function useSendPasswordReset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: platformUsersService.sendPasswordReset,
    // The email is recorded in the audit log.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PLATFORM_KEYS.audit }),
  });
}
