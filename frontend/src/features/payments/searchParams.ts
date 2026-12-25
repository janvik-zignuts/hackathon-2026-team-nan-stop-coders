import { parseAsBoolean, parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { ORDER_STATUSES } from './types';

/** The subscriptions, invoices and transactions pages share these. Each page reads the ones it needs. */
export const paymentsSearchParams = {
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral(ORDER_STATUSES),
  payment_reported: parseAsBoolean.withDefault(false),
  organisation_id: parseAsString,
  /** The order whose details are open. */
  order: parseAsString,
  /** The invoice that is shown instead of the list. */
  invoice: parseAsString,
};
