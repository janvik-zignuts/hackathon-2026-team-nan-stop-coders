import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useCandidate = (id: string) => useQuery(candidateQueries.detail(id));
