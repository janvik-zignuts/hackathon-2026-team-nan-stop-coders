import { useQuery } from '@tanstack/react-query';

import type { CandidateListQuery } from '../../types';
import { candidateQueries } from '../candidatesQueries';

export const useCandidates = (query: CandidateListQuery) => useQuery(candidateQueries.list(query));
