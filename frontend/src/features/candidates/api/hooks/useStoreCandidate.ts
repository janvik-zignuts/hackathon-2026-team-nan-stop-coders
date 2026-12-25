import { useQueryClient } from '@tanstack/react-query';

import type { CandidateProfile } from '../../types';
import { candidateQueries } from '../candidatesQueries';

/** Shows a saved candidate everywhere. Pass it as a mutation's `onSuccess`. */
export function useStoreCandidate() {
  const queryClient = useQueryClient();
  return (candidate: CandidateProfile) => {
    const id = candidate.application_id;
    queryClient.setQueryData(candidateQueries.detail(id).queryKey, candidate);
    // A new job is matched with the resume again, so the old result must not show.
    queryClient.removeQueries({ queryKey: candidateQueries.resumeMatch(id, true).queryKey });
    return queryClient.invalidateQueries({ queryKey: candidateQueries.lists() });
  };
}
