import { useMutation, useQueryClient } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

// One hook for each API action: useMutation to write, useQuery to read.
export function useDeleteUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: usersService.remove,
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: userQueries.detail(id).queryKey });
      return queryClient.invalidateQueries({ queryKey: userQueries.lists() });
    },
  });
}
