import { skipToken, useQuery } from '@tanstack/react-query';

import { jobQueries } from '../jobsQueries';

/** Idle while there is no ID. */
export const useJob = (id: string | null) =>
  useQuery({ ...jobQueries.detail(id ?? ''), ...(id ? {} : { queryFn: skipToken }) });
