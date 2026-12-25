import { useMutation, useQueryClient } from '@tanstack/react-query';

import { templateQueries } from '../templatesQueries';
import { templatesService } from '../templatesService';

export function useUpdateQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: templatesService.updateQuestion,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: templateQueries.all() }),
  });
}
