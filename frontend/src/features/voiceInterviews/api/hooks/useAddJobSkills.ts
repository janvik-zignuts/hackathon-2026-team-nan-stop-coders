import { useMutation, useQueryClient } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';
import { voiceInterviewsService } from '../voiceInterviewsService';

type Variables = { jobId: string; names: readonly string[] };

export function useAddJobSkills(applicationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ jobId, names }: Variables) => voiceInterviewsService.addJobSkills(jobId, names),
    onSuccess: () => {
      // The queries of the features `jobs` and `candidates`. The form of an opening saves every skill it was opened
      // with, so an old copy would remove the new ones. And the match of the resume is about other skills now.
      queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[0] === 'jobs' });
      void queryClient.invalidateQueries({ predicate: ({ queryKey }) => queryKey[0] === 'candidates' });
      return queryClient.invalidateQueries({
        queryKey: voiceInterviewQueries.inviteContext(applicationId, true).queryKey,
      });
    },
  });
}
