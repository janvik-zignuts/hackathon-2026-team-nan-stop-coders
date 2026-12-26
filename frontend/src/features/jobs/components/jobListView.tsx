'use client';

import Link from 'next/link';
import { useRef } from 'react';

import { EmptyState } from '@/components/emptyState';
import { SearchInput } from '@/components/searchInput';
import { StatusFilterMenu } from '@/components/statusFilterMenu';
import { Button } from '@/components/ui/button';
import { useFlip } from '@/lib/motion/useFlip';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';

import type { JobFilters } from '../searchParams';
import type { JobListItem } from '../types';
import { JobCard, JobCardSkeleton } from './jobCard';

const STATUS_OPTIONS = [
  { value: 'all', label: 'All openings' },
  { value: 'draft', label: 'Draft' },
  { value: 'active', label: 'Active' },
  { value: 'closed', label: 'Closed' },
] as const;

const GRID_CLASSNAME = 'grid grid-cols-[repeat(auto-fit,minmax(min(26.25rem,100%),1fr))] gap-4';

/** The loading placeholder for the whole list: the same grid, filled with card-shaped skeletons. */
export function JobListSkeleton({ count = 6 }: { count?: number }) {
  return (
    <div className={GRID_CLASSNAME} aria-hidden>
      {Array.from({ length: count }, (_, index) => (
        <JobCardSkeleton key={index} />
      ))}
    </div>
  );
}

type JobListViewProps = {
  jobs: JobListItem[];
  total: number;
  isRefreshing: boolean;
  filters: JobFilters;
  onFiltersChange: (patch: Partial<JobFilters>) => void;
  onShowAll: () => void;
};

export function JobListView({ jobs, total, isRefreshing, filters, onFiltersChange, onShowAll }: JobListViewProps) {
  const listRef = useRef<HTMLUListElement>(null);
  const capture = useFlip(listRef, filters.status);

  if (!jobs.length && !filters.search && filters.status === 'all') {
    return (
      <EmptyState
        title="No openings yet"
        description="Create the first one to start adding candidates."
        actions={
          <Button nativeButton={false} render={<Link href="/openings/new" />}>
            Create an opening
          </Button>
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div role="search" className="flex items-end gap-3">
        <SearchInput
          label="Search by title"
          placeholder="Search openings"
          value={filters.search}
          onValueChange={(search) => onFiltersChange({ search })}
          containerClassName="flex-1"
        />
        <StatusFilterMenu
          label="Filter by status"
          value={filters.status}
          onValueChange={(status) => {
            capture();
            onFiltersChange({ status });
          }}
          options={STATUS_OPTIONS}
        />
      </div>
      <p role="status" className="text-muted-foreground">
        <span className="sr-only">{isRefreshing ? 'Updating openings…' : ''}</span>
        {isRefreshing ? '\u00A0' : `Showing ${jobs.length} of ${total}`}
      </p>
      {isRefreshing ? (
        <JobListSkeleton count={jobs.length || 6} />
      ) : jobs.length ? (
        <ul ref={listRef} {...REVEAL_GROUP} className={GRID_CLASSNAME}>
          {jobs.map((job) => (
            <li key={job.id} data-flip-id={job.id}>
              <JobCard job={job} />
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          title={!filters.search && filters.status === 'active' ? 'No active openings' : 'No openings match'}
          actions={
            <Button type="button" variant="outline" onClick={onShowAll}>
              Show all openings
            </Button>
          }
        />
      )}
    </div>
  );
}
