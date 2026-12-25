import { useMutation, useQueryClient } from '@tanstack/react-query';

import { templateQueries } from '../templatesQueries';
import { templatesService } from '../templatesService';

export function useRemoveQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: templatesService.removeQuestion,
    onSuccess: () => queryClient.invalidateQueries(templateQueries.current()),
  });
}
