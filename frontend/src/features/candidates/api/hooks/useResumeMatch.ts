import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useResumeMatch = (id: string, hasResume: boolean) => useQuery(candidateQueries.resumeMatch(id, hasResume));
