import { useQueryClient } from '@tanstack/react-query';

import type { Candidate } from '../../types';
import { candidateQueries } from '../candidatesQueries';

/** Shows a changed candidate everywhere. Pass it as a mutation's `onSuccess`. */
export function useStoreCandidate() {
  const queryClient = useQueryClient();
  return (candidate: Candidate) => {
    queryClient.setQueryData(candidateQueries.detail(candidate.id).queryKey, candidate);
    return queryClient.invalidateQueries({ queryKey: candidateQueries.lists() });
  };
}
