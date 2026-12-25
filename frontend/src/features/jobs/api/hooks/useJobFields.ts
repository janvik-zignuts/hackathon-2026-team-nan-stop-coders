import { useQuery } from '@tanstack/react-query';

import { jobQueries } from '../jobsQueries';

export const useJobFields = () => useQuery(jobQueries.fields());
