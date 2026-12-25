import { useMutation, useQueryClient } from '@tanstack/react-query';

import { questionQueries } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useSaveQuestion() {
  const queryClient = useQueryClient();
  // Also after an error: a 404 means that the list is out of date.
  return useMutation({
    mutationFn: questionsService.save,
    onSettled: () => queryClient.invalidateQueries({ queryKey: questionQueries.saved() }),
  });
}
