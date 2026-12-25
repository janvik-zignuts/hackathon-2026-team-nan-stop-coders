import { useMutation, useQueryClient } from '@tanstack/react-query';

import { discussionQueries } from '../discussionsQueries';
import { discussionsService } from '../discussionsService';

export function useSuggestTopics() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: discussionsService.suggestTopics,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: discussionQueries.setup().queryKey }),
  });
}
