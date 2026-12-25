import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';

export const useRatings = (id: string) => useQuery(reviewQueries.ratings(id));
