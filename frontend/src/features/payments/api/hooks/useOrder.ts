import { useQuery } from '@tanstack/react-query';

import { billingQueries } from '../billingQueries';

export const useOrder = (id: string | null) => useQuery(billingQueries.order(id));
