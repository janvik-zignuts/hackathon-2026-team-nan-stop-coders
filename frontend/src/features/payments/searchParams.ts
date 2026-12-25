import { parseAsBoolean, parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { ORDER_STATUSES, PAYMENT_STATUSES } from './types';

export const SECTIONS = ['orders', 'payments', 'invoices'] as const;
export type Section = (typeof SECTIONS)[number];

/** `status` belongs to the open section: order and payment statuses share the key, as in the API. */
export const paymentsSearchParams = {
  tab: parseAsStringLiteral(SECTIONS).withDefault('payments'),
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral([...ORDER_STATUSES, ...PAYMENT_STATUSES]),
  payment_reported: parseAsBoolean.withDefault(false),
  organisation_id: parseAsString,
  /** The order whose details are open. */
  order: parseAsString,
  /** The invoice that is shown instead of the list. */
  invoice: parseAsString,
};
