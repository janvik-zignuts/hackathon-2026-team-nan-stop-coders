import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';
import type { CandidateListParams } from '../candidatesService';

export const useCandidates = (params: CandidateListParams) => useQuery(candidateQueries.list(params));
