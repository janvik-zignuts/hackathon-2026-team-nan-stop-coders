import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshInterviewers } from '../interviewersQueries';
import { interviewersService } from '../interviewersService';

export function useCreateInterviewer() {
  const queryClient = useQueryClient();
  return useMutation({ mutationFn: interviewersService.create, onSettled: () => refreshInterviewers(queryClient) });
}
