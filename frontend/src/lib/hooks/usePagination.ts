'use client';

import { useQueryStates } from 'nuqs';

import { clampPage, clampPageSize, getPaginationSearchParams } from '@/lib/pagination';

/**
 * Page and page size, kept in the URL. A component that calls this needs a Suspense boundary above it,
 * or the production build fails.
 */
export function usePagination(defaultPageSize?: number) {
  const [{ page, page_size: pageSize }, setParams] = useQueryStates(getPaginationSearchParams(defaultPageSize));

  return {
    page,
    pageSize,
    /** Pass an updater for next and previous, `setPage((page) => page + 1)`, so quick clicks are not lost. */
    setPage: (next: number | ((page: number) => number)) => {
      const resolve = (current: number) => clampPage(typeof next === 'function' ? next(current) : next);
      // Pushing the same page would add a history entry, and Back would seem to do nothing.
      if (resolve(page) === page) return;
      void setParams((current) => ({ page: resolve(current.page) }));
    },
    /** Returns to page 1, because the old page number points at different rows. */
    setPageSize: (next: number) =>
      void setParams({ page_size: clampPageSize(next), page: null }, { history: 'replace' }),
    /** Call in the same event handler as a search or filter change. Both land in one URL update. */
    resetPage: () => void setParams({ page: null }, { history: 'replace' }),
  };
}
