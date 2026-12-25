import { useMutation, useQueryClient } from '@tanstack/react-query';

import { authService } from '../authService';

/** Follow with a full page navigation, so nothing of this user stays in memory. */
export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authService.logout,
    onSuccess: () => queryClient.clear(),
  });
}
