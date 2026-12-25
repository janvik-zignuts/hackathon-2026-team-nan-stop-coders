import { useQuery } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import type { TransactionParams } from '../organisationsService';

export const useCreditTransactions = (id: string, params: TransactionParams) =>
  useQuery(organisationQueries.transactions(id, params));
