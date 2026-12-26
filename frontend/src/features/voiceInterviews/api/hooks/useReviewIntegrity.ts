import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { IntegrityReviewInput } from '../../types';
import { voiceInterviewQueries } from '../voiceInterviewQueries';
import { voiceInterviewsService } from '../voiceInterviewsService';

export function useReviewIntegrity(interviewId: string) {
  const queryClient = useQueryClient();
  const { queryKey } = voiceInterviewQueries.integrityTimeline(interviewId);
  return useMutation({
    mutationFn: (input: IntegrityReviewInput) => voiceInterviewsService.reviewIntegrity(interviewId, input),
    onSuccess: (saved) => {
      // Not read again: each reading of the timeline is written to the audit log.
      queryClient.setQueryData(
        queryKey,
        (timeline) =>
          timeline && { ...timeline, items: timeline.items.map((item) => (item.id === saved.id ? saved : item)) },
      );
      // The candidate's report counts what still has to be looked at.
      void queryClient.invalidateQueries({ predicate: (query) => query.queryKey[0] === 'reports' });
      return queryClient.invalidateQueries({ queryKey: voiceInterviewQueries.integrity(interviewId).queryKey });
    },
  });
}
