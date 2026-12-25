import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';

export const useHomeActions = () => useQuery(reviewQueries.homeActions());
