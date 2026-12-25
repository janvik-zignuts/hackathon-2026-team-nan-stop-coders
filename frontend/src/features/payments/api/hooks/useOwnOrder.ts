import { useQuery } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';

export const useOwnOrder = (id: string) => useQuery(ownBillingQueries.order(id));
