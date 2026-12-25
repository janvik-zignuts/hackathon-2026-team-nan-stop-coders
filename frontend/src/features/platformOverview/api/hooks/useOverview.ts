import { useQuery } from '@tanstack/react-query';

import { overviewQueries } from '../overviewQueries';

export const useOverview = () => useQuery(overviewQueries.get());
