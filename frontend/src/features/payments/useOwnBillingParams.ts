'use client';

import { useQueryStates } from 'nuqs';

import { clampPage, clampPageSize } from '@/lib/pagination';

import { ownBillingSearchParams, type OwnBillingTab } from './searchParams';

/** Each list's page number and its rows per page. */
const ROWS_KEYS = {
  invoices_page: 'invoices_rows',
  orders_page: 'orders_rows',
  history_page: 'history_rows',
} as const;

export type OwnBillingList = keyof typeof ROWS_KEYS;

/** The URL of the owner's Payments page. It has three lists, so each has its own page number and rows per page. */
export function useOwnBillingParams() {
  const [params, setParams] = useQueryStates(ownBillingSearchParams);
  return {
    params,
    /** Each list keeps its page, so coming back to a tab shows the same rows. */
    setTab: (tab: OwnBillingTab) => void setParams({ tab }),
    setPage: (list: OwnBillingList) => (next: (page: number) => number) =>
      void setParams((current) => ({ [list]: clampPage(next(current[list])) })),
    /** Returns to page 1, because the old page number points at different rows. */
    setPageSize: (list: OwnBillingList) => (pageSize: number) =>
      void setParams({ [list]: null, [ROWS_KEYS[list]]: clampPageSize(pageSize) }, { history: 'replace' }),
    openInvoice: (invoice: string) => void setParams({ invoice }, { history: 'push' }),
    closeInvoice: () => void setParams({ invoice: null }),
  };
}
