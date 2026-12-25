'use client';

import { useQueryStates } from 'nuqs';

import { usePagination } from '@/lib/hooks/usePagination';
import { DEFAULT_ROWS } from '@/lib/pagination';

import { paymentsSearchParams, type Section } from './searchParams';

/** The URL of the payments screen. A filter change always returns to page 1. */
export function usePaymentsParams() {
  const [params, setParams] = useQueryStates(paymentsSearchParams);
  const pagination = usePagination(DEFAULT_ROWS);

  return {
    params,
    ...pagination,
    setFilters: (patch: Partial<Pick<typeof params, 'status' | 'payment_reported' | 'organisation_id'>>) => {
      void setParams(patch);
      pagination.resetPage();
    },
    setSearch: (search: string) => {
      void setParams({ search: search || null });
      pagination.resetPage();
    },
    openSection: (tab: Section) => {
      void setParams(
        { tab, search: null, status: null, payment_reported: null, order: null, invoice: null },
        { history: 'push' },
      );
      pagination.resetPage();
    },
    openOrder: (order: string) => void setParams({ order }, { history: 'push' }),
    closeOrder: () => void setParams({ order: null }),
    openInvoice: (invoice: string) => void setParams({ invoice }, { history: 'push' }),
    closeInvoice: () => void setParams({ invoice: null }),
  };
}
