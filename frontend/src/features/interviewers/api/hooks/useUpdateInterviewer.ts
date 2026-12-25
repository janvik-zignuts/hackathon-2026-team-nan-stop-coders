import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshInterviewers } from '../interviewersQueries';
import { interviewersService } from '../interviewersService';

type Variables = Parameters<typeof interviewersService.update>;

export function useUpdateInterviewer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (variables: Variables) => interviewersService.update(...variables),
    onSettled: () => refreshInterviewers(queryClient),
  });
}
