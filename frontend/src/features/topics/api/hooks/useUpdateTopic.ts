import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshTopics } from '../topicsQueries';
import { topicsService } from '../topicsService';

type Variables = Parameters<typeof topicsService.update>;

export function useUpdateTopic() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (variables: Variables) => topicsService.update(...variables),
    onSettled: () => refreshTopics(queryClient),
  });
}
