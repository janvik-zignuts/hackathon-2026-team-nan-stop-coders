import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshInterviewers } from '../interviewersQueries';
import { interviewersService } from '../interviewersService';

export function useRemoveInterviewer() {
  const queryClient = useQueryClient();
  return useMutation({ mutationFn: interviewersService.remove, onSettled: () => refreshInterviewers(queryClient) });
}
