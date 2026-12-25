'use client';

import { AsyncContent } from '@/components/asyncContent';
import { PageControls } from '@/components/pageControls';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';

import { useJobs } from '../api/hooks/useJobs';
import { useJobFilters } from '../useJobFilters';
import { JobListSkeleton, JobListView } from './jobListView';

export function JobListSection() {
  const { filters, setFilters, showAll } = useJobFilters();
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination();
  // The search field only commits its value after it stops changing, so this needs no debounce of its own.
  const jobs = useJobs({
    search: filters.search,
    status: filters.status === 'all' ? undefined : filters.status,
    page,
    page_size: pageSize,
  });
  useClampPage(jobs.isPlaceholderData ? undefined : jobs.data?.total);

  return (
    <AsyncContent
      data={jobs.data}
      error={jobs.error}
      onRetry={() => void jobs.refetch()}
      loadingLabel="Loading openings…"
      skeleton={<JobListSkeleton />}
    >
      {(list) => (
        <>
          <JobListView
            jobs={list.items}
            total={list.total}
            isRefreshing={jobs.isPlaceholderData}
            filters={filters}
            onFiltersChange={(patch) => {
              void setFilters(patch);
              resetPage();
            }}
            onShowAll={() => {
              void showAll();
              resetPage();
            }}
          />
          <PageControls
            page={page}
            pageSize={pageSize}
            total={list.total}
            onPageChange={setPage}
            onPageSizeChange={setPageSize}
          />
        </>
      )}
    </AsyncContent>
  );
}
