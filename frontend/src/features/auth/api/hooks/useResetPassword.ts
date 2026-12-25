import { useMutation, useQueryClient } from '@tanstack/react-query';

import { authService } from '../authService';

export function useResetPassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authService.resetPassword,
    // The API ends this browser's login, so nothing of that user may stay in memory.
    onSuccess: () => queryClient.clear(),
  });
}
