import { parseAsBoolean, parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { DEFAULT_ROWS, getPaginationSearchParams } from '@/lib/pagination';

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

const ownListParams = getPaginationSearchParams(DEFAULT_ROWS);

/** The tabs of the owner's Payments page. */
export const OWN_BILLING_TABS = ['overview', 'invoices', 'orders', 'history'] as const;
export type OwnBillingTab = (typeof OWN_BILLING_TABS)[number];

/** The owner's Payments page. */
export const ownBillingSearchParams = {
  tab: parseAsStringLiteral(OWN_BILLING_TABS).withDefault('overview').withOptions({ history: 'push' }),
  /** The invoice that is shown instead of the page. */
  invoice: parseAsString,
  invoices_page: ownListParams.page,
  invoices_rows: ownListParams.page_size,
  orders_page: ownListParams.page,
  orders_rows: ownListParams.page_size,
  history_page: ownListParams.page,
  history_rows: ownListParams.page_size,
};
