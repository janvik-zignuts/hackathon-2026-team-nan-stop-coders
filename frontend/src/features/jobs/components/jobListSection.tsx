'use client';

import { AsyncContent } from '@/components/asyncContent';
import { MAX_PAGE_SIZE } from '@/lib/pagination';

import { useJobs } from '../api/hooks/useJobs';
import { useJobFilters } from '../useJobFilters';
import { JobListSkeleton, JobListView } from './jobListView';

export function JobListSection() {
  const { filters, setFilters, reset } = useJobFilters();
  // The search field only commits its value after it stops changing, so this needs no debounce of its own.
  // No page control yet: an organisation's openings are expected to stay well under one page.
  const jobs = useJobs({
    search: filters.search,
    status: filters.status === 'all' ? undefined : filters.status,
    page: 1,
    page_size: MAX_PAGE_SIZE,
  });

  return (
    <AsyncContent
      data={jobs.data}
      error={jobs.error}
      onRetry={() => void jobs.refetch()}
      loadingLabel="Loading openings…"
      skeleton={<JobListSkeleton />}
    >
      {(list) => (
        <JobListView
          jobs={list.items}
          total={list.total}
          isRefreshing={jobs.isPlaceholderData}
          filters={filters}
          onFiltersChange={setFilters}
          onReset={reset}
        />
      )}
    </AsyncContent>
  );
}
