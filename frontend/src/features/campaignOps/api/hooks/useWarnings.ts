import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';

export const useWarnings = (id: string) => useQuery(reviewQueries.warnings(id));
