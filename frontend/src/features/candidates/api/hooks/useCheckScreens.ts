import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';
import { candidatesService } from '../candidatesService';

export function useCheckScreens(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => candidatesService.checkScreens(id),
    onSuccess: (setup) => queryClient.setQueryData(candidateQueries.screenSetup(id).queryKey, setup),
  });
}
