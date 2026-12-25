import { useQuery } from '@tanstack/react-query';

import { attemptQueries } from '../attemptQueries';

export const useInterview = (id: string) => useQuery(attemptQueries.interview(id));
