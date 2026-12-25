import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

export function useTransferOwnership() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, memberId }: { id: string; memberId: string }) =>
      organisationsService.transferOwnership(id, memberId),
    // Also after an error: a 409 means it changed elsewhere and the screen is out of date.
    onSettled: () => refreshAfterChange(queryClient),
  });
}
