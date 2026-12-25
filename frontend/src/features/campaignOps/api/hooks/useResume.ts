import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';

export const useResume = (id: string) => useQuery(reviewQueries.resume(id));
