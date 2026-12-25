import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useJobSkills = (jobId: string) => useQuery(candidateQueries.jobSkills(jobId));
