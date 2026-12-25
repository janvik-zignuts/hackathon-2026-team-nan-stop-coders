'use client';

import { useQueryStates } from 'nuqs';
import { useEffect } from 'react';

import { getPageCount, getPaginationSearchParams } from '@/lib/pagination';

/**
 * Moves to the last page when the current one no longer exists, such as after its last row is deleted.
 * Pass undefined until the total belongs to the current request:
 * `useClampPage(isPlaceholderData ? undefined : data?.total)`. A previous filter's total would move the user wrongly.
 * Give it the same `defaultPageSize` as `usePagination`.
 */
export function useClampPage(total: number | undefined, defaultPageSize?: number) {
  const [{ page, page_size: pageSize }, setParams] = useQueryStates(getPaginationSearchParams(defaultPageSize));
  const lastPage = total === undefined ? undefined : getPageCount(total, pageSize);

  useEffect(() => {
    if (lastPage === undefined || page <= lastPage) return;
    // Replaced, not pushed, or Back would return to the missing page.
    void setParams({ page: lastPage }, { history: 'replace' });
  }, [lastPage, page, setParams]);
}
