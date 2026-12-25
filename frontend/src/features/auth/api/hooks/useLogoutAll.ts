import { useMutation, useQueryClient } from '@tanstack/react-query';

import { authService } from '../authService';

/** Follow with a full page navigation, as with `useLogout`. */
export function useLogoutAll() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authService.logoutAll,
    onSuccess: () => queryClient.clear(),
  });
}
