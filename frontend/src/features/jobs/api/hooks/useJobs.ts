import { useQuery } from '@tanstack/react-query';

import type { JobListQuery } from '../../types';
import { jobQueries } from '../jobsQueries';

export const useJobs = (filters: JobListQuery) => useQuery(jobQueries.list(filters));
