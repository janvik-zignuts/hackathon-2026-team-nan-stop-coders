import { useQuery } from '@tanstack/react-query';

import type { CandidateFilters } from '../../searchParams';
import { candidateQueries } from '../candidatesQueries';

export const useCandidates = (filters: CandidateFilters) => useQuery(candidateQueries.list(filters));
