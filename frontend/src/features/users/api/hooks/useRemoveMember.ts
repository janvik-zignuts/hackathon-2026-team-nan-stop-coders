import { useMutation, useQueryClient } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

export function useRemoveMember() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: usersService.remove,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: userQueries.lists() }),
  });
}
