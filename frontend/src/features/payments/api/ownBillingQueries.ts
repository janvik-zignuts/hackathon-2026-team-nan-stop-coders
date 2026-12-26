import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { MAX_PAGE_SIZE } from '@/lib/pagination';
import { OWN_BILLING_OVERVIEW_KEY } from '@/lib/platform/ownCredits';
import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import type { Order } from '../types';
import { ownBillingService, type PageParams } from './ownBillingService';

const ROOT = PLATFORM_KEYS.ownBilling;
const POLL_MS = 5000;
/** Two minutes. After that the email tells the owner. */
const MAX_POLLS = 24;

const isWaitingForBank = (order: Order | undefined) =>
  order?.status === 'awaiting_payment' && !order.payment_reported_at;

export const ownBillingQueries = {
  all: () => ROOT,
  overview: () =>
    queryOptions({
      queryKey: OWN_BILLING_OVERVIEW_KEY,
      queryFn: ({ signal }) => ownBillingService.overview({ signal }),
    }),
  orders: (params: PageParams) =>
    queryOptions({
      queryKey: [...ROOT, 'orders', params],
      queryFn: ({ signal }) => ownBillingService.orders(params, { signal }),
      placeholderData: keepPreviousData,
    }),
  /**
   * One order after its payment, or null when there is none. The API has no endpoint for one order, so it is
   * looked up among the newest ones. Asks again for a while, because the bank can confirm later than the page.
   */
  order: (id: string) =>
    queryOptions({
      queryKey: [...ROOT, 'order', id],
      queryFn: ({ signal }) => ownBillingService.orders({ page: 1, page_size: MAX_PAGE_SIZE }, { signal }),
      select: ({ items }) => items.find((order) => order.id === id) ?? null,
      refetchInterval: ({ state }) =>
        state.dataUpdateCount < MAX_POLLS && isWaitingForBank(state.data?.items.find((order) => order.id === id))
          ? POLL_MS
          : false,
    }),
  creditHistory: (params: PageParams) =>
    queryOptions({
      queryKey: [...ROOT, 'credit-history', params],
      queryFn: ({ signal }) => ownBillingService.creditHistory(params, { signal }),
      placeholderData: keepPreviousData,
    }),
  invoices: (params: PageParams) =>
    queryOptions({
      queryKey: [...ROOT, 'invoices', params],
      queryFn: ({ signal }) => ownBillingService.invoices(params, { signal }),
      placeholderData: keepPreviousData,
    }),
  invoice: (id: string) =>
    queryOptions({
      queryKey: [...ROOT, 'invoice', id],
      queryFn: ({ signal }) => ownBillingService.invoice(id, { signal }),
    }),
};
