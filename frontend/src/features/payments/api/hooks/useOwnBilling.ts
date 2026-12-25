import { useQuery } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';

/** `isAlwaysFresh` asks again when the component appears, such as for the credits right after a payment. */
export const useOwnBilling = ({ isAlwaysFresh = false }: { isAlwaysFresh?: boolean } = {}) =>
  useQuery({ ...ownBillingQueries.overview(), ...(isAlwaysFresh && { refetchOnMount: 'always' as const }) });
