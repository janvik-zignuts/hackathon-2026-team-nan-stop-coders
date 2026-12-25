'use client';

import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { Button } from '@/components/ui/button';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';
import { getPageCount } from '@/lib/pagination';

import { useJobs } from '../api/hooks/useJobs';
import { jobStatusLabels } from '../display';
import { jobListSearchParams } from '../searchParams';
import { JOB_STATUSES } from '../types';
import { JobCard } from './jobCard';

const FILTERS = [
  { value: 'all', label: 'All positions' },
  ...JOB_STATUSES.map((status) => ({ value: status, label: jobStatusLabels[status] })),
] as const;

export function JobListSection() {
  const [{ status, page, page_size }, setParams] = useQueryStates(jobListSearchParams);
  const jobs = useJobs({ status: status === 'all' ? undefined : status, page, page_size });
  const isFiltered = status !== 'all' || page > 1;

  return (
    <>
      <FilterPills
        label="Filter by status"
        options={FILTERS}
        value={status}
        onValueChange={(next) => void setParams({ status: next, page: 1 }, { history: 'replace' })}
      />
      <AsyncContent
        data={jobs.data}
        error={jobs.error}
        onRetry={() => void jobs.refetch()}
        loadingLabel="Loading positions…"
      >
        {({ items, total }) =>
          items.length ? (
            <>
              <ul
                {...REVEAL_GROUP}
                aria-busy={jobs.isPlaceholderData}
                className="grid grid-cols-[repeat(auto-fit,minmax(min(26.25rem,100%),1fr))] gap-4 transition-opacity aria-busy:opacity-60"
              >
                {items.map((job) => (
                  <li key={job.id}>
                    <JobCard job={job} />
                  </li>
                ))}
              </ul>
              <PageControls
                page={page}
                pageCount={getPageCount(total, page_size)}
                onPageChange={(next) => void setParams((current) => ({ page: next(current.page) }))}
              />
            </>
          ) : (
            <EmptyState
              title={isFiltered ? 'No positions match' : 'No positions yet'}
              description={isFiltered ? 'Try another status.' : 'The jobs of your campaigns show up here.'}
              actions={
                isFiltered && (
                  <Button type="button" variant="outline" onClick={() => void setParams(null)}>
                    Show all positions
                  </Button>
                )
              }
            />
          )
        }
      </AsyncContent>
    </>
  );
}
