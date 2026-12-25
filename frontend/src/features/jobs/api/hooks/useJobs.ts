import { useQuery } from '@tanstack/react-query';

import { jobQueries } from '../jobsQueries';
import type { JobListParams } from '../jobsService';

export const useJobs = (params: JobListParams) => useQuery(jobQueries.list(params));
