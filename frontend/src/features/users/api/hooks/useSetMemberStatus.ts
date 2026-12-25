import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { Member } from '../../types';
import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

type Variables = { id: string; status: Member['status'] };

export function useSetMemberStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: Variables) => usersService.setStatus(id, status),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: userQueries.lists() }),
  });
}
