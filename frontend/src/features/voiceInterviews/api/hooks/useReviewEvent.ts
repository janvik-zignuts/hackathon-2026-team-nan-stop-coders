import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { EventReviewInput } from '../../types';
import { voiceInterviewQueries } from '../voiceInterviewQueries';
import { voiceInterviewsService } from '../voiceInterviewsService';

export function useReviewEvent(interviewId: string) {
  const queryClient = useQueryClient();
  const { queryKey } = voiceInterviewQueries.events(interviewId);
  return useMutation({
    mutationFn: (input: EventReviewInput) => voiceInterviewsService.reviewEvent(interviewId, input),
    onSuccess: (saved) =>
      queryClient.setQueryData(queryKey, (events) => events?.map((event) => (event.id === saved.id ? saved : event))),
  });
}
