import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshInterviewers } from '../interviewersQueries';
import { interviewersService } from '../interviewersService';

export function usePublishInterviewer() {
  const queryClient = useQueryClient();
  return useMutation({ mutationFn: interviewersService.publish, onSettled: () => refreshInterviewers(queryClient) });
}
