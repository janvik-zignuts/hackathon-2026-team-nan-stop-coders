import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshTopics } from '../topicsQueries';
import { topicsService } from '../topicsService';

export function useRemoveTopic() {
  const queryClient = useQueryClient();
  // Also after an error: a 404 means that the list is out of date.
  return useMutation({ mutationFn: topicsService.remove, onSettled: () => refreshTopics(queryClient) });
}
