import { useQuery } from '@tanstack/react-query';

import { jobQueries } from '../jobsQueries';

export const useJobs = () => useQuery(jobQueries.list());
