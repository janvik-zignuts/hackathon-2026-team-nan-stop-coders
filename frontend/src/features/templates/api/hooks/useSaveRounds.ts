import { useMutation, useQueryClient } from '@tanstack/react-query';

import { templateQueries } from '../templatesQueries';
import { templatesService } from '../templatesService';

export function useSaveRounds() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: templatesService.saveRounds,
    onSuccess: (template) => queryClient.setQueryData(templateQueries.current().queryKey, template),
  });
}
