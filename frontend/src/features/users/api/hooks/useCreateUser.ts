import { useMutation, useQueryClient } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

// One hook for each API action: useMutation to write, useQuery to read.
export function useCreateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: usersService.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: userQueries.lists() }),
  });
}
