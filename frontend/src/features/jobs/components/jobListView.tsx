'use client';

import Link from 'next/link';
import { useRef } from 'react';

import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { Button } from '@/components/ui/button';
import { useFlip } from '@/lib/motion/useFlip';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';

import type { Job, JobField, JobFieldCode } from '../types';
import { JobCard } from './jobCard';

type JobListViewProps = {
  jobs: Job[];
  fields: JobField[];
  field: JobFieldCode | 'all';
  onFieldChange: (field: JobFieldCode | 'all') => void;
};

export function JobListView({ jobs, fields, field, onFieldChange }: JobListViewProps) {
  const listRef = useRef<HTMLUListElement>(null);
  const capture = useFlip(listRef, field);

  if (!jobs.length) {
    return (
      <EmptyState
        title="No positions yet"
        description="Create the first one to start adding candidates."
        actions={
          <Button nativeButton={false} render={<Link href="/positions/new" />}>
            Create a position
          </Button>
        }
      />
    );
  }

  const nameOf = (code: JobFieldCode) => fields.find((item) => item.code === code)?.name ?? code;
  const usedFields = [...new Set(jobs.map((job) => job.field))];
  const visible = jobs.filter((job) => field === 'all' || job.field === field);

  return (
    <>
      <FilterPills
        label="Filter by field"
        value={field}
        onValueChange={(next) => {
          capture();
          onFieldChange(next);
        }}
        options={[
          { value: 'all', label: 'All positions' },
          ...usedFields.map((code) => ({ value: code, label: nameOf(code) })),
        ]}
      />
      {visible.length ? (
        <ul
          ref={listRef}
          {...REVEAL_GROUP}
          className="grid grid-cols-[repeat(auto-fit,minmax(min(26.25rem,100%),1fr))] gap-4"
        >
          {visible.map((job) => (
            <li key={job.id} data-flip-id={job.id}>
              <JobCard job={job} fieldName={nameOf(job.field)} />
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          title="No positions in this field"
          actions={
            <Button type="button" variant="outline" onClick={() => onFieldChange('all')}>
              Show all positions
            </Button>
          }
        />
      )}
    </>
  );
}
