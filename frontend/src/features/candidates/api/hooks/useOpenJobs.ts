import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useOpenJobs = () => useQuery(candidateQueries.openJobs());
