import { useMutation, useQueryClient } from '@tanstack/react-query';

import { templateQueries } from '../templatesQueries';
import { templatesService } from '../templatesService';

export function useRegenerateQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: templatesService.regenerateQuestion,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: templateQueries.all() }),
  });
}
