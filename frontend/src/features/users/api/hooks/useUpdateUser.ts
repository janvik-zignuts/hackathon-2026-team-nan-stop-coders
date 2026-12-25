import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { UserInput } from '../../schema';
import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

type Variables = { id: string; patch: Partial<UserInput> };

// One hook for each API action: useMutation to write, useQuery to read.
export function useUpdateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, patch }: Variables) => usersService.update(id, patch),
    onSuccess: (_data, { id }) => {
      queryClient.invalidateQueries({ queryKey: userQueries.detail(id).queryKey });
      return queryClient.invalidateQueries({ queryKey: userQueries.lists() });
    },
  });
}
