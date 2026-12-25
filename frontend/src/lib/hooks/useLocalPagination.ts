'use client';

import { useState } from 'react';

import { DEFAULT_ROWS } from '@/lib/pagination';

/**
 * Page and page size for a small list inside a panel or a dialog, which does not belong in the URL.
 * A list that is the page itself uses `usePagination`.
 */
export function useLocalPagination(defaultPageSize: number = DEFAULT_ROWS) {
  const [page, setPage] = useState(1);
  const [pageSize, setSize] = useState(defaultPageSize);

  return {
    page,
    pageSize,
    setPage,
    /** Returns to page 1, because the old page number points at different rows. */
    setPageSize: (next: number) => {
      setSize(next);
      setPage(1);
    },
  };
}
