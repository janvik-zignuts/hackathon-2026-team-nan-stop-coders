import { useMutation, useQueryClient } from '@tanstack/react-query';

import { sessionQueries } from '@/lib/auth/sessionQueries';

import { authService } from '../authService';

// One hook for each API action: useMutation to write, useQuery to read.
export function useLogin() {
  const queryClient = useQueryClient();
  const { queryKey } = sessionQueries.current();
  return useMutation({
    mutationFn: authService.login,
    onSuccess: async (session) => {
      await queryClient.cancelQueries({ queryKey }); // a late "signed out" answer must not overwrite this
      // Data left from an expired session may belong to another user.
      queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== queryKey[0] });
      queryClient.setQueryData(queryKey, session);
    },
  });
}
