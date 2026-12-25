import { useMutation, useQueryClient } from '@tanstack/react-query';

import { sessionQueries } from '@/lib/auth/sessionQueries';

import { authService } from '../authService';

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  const { queryKey } = sessionQueries.current();
  return useMutation({
    mutationFn: authService.updateProfile,
    // Only the name changed, so unlike a login the other queries stay.
    onSuccess: async (session) => {
      await queryClient.cancelQueries({ queryKey }); // an older answer must not bring the old name back
      queryClient.setQueryData(queryKey, session);
    },
  });
}
