import Link from 'next/link';

import { Panel, type PanelTone } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { getOpeningPath } from '@/lib/openingPath';
import { Can } from '@/lib/rbac/can';

import { describeExperience, employmentTypeLabel, JOB_STATUS_LABELS } from '../display';
import type { JobListItem, JobStatus } from '../types';

const STATUS_TONE: Record<JobStatus, PanelTone> = { draft: 'sun', active: 'mint', closed: 'muted' };
const STATUS_BADGE: Record<JobStatus, 'secondary' | 'success' | 'plain'> = {
  draft: 'secondary',
  active: 'success',
  closed: 'plain',
};

export function JobCard({ job }: { job: JobListItem }) {
  const details = [employmentTypeLabel(job.employment_type), describeExperience(job.experience_min, job.experience_max)]
    .filter(Boolean)
    .join(' · ');

  // A backend from before this field does not send it.
  const isUnprepared = job.is_ready === false && job.status !== 'closed';

  return (
    <Panel as="article" tone={STATUS_TONE[job.status]} className="h-full">
      <div className="flex min-w-0 flex-col gap-2">
        <p className="flex flex-wrap items-center gap-2">
          {job.department || 'No department set'}
          <Badge variant={STATUS_BADGE[job.status]}>{JOB_STATUS_LABELS[job.status]}</Badge>
          {isUnprepared && <Badge variant="warning">Not ready for campaigns</Badge>}
        </p>
        <h2 className="break-words">{job.title}</h2>
        <p>{details || 'No employment type or experience set'}</p>
        <p>
          {job.openings} {job.openings === 1 ? 'opening' : 'openings'}
        </p>
      </div>
      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <strong className="tabular-nums">
          {job.skill_count} {job.skill_count === 1 ? 'skill' : 'skills'} assessed · {job.active_applications} active{' '}
          {job.active_applications === 1 ? 'application' : 'applications'}
        </strong>
        <div className="flex flex-wrap gap-2">
          <Can permissions={['campaigns.update']}>
            <Button
              variant="outline"
              nativeButton={false}
              render={<Link href={getOpeningPath(job.id, isUnprepared ? 'skills' : undefined)} />}
            >
              {isUnprepared ? 'Prepare opening' : 'Edit opening'}
              <span className="sr-only"> {job.title}</span>
            </Button>
          </Can>
          <Button
            nativeButton={false}
            render={<Link href={`/candidates?${new URLSearchParams({ job_id: job.id })}`} />}
          >
            View candidates<span className="sr-only"> for {job.title}</span>
          </Button>
        </div>
      </div>
    </Panel>
  );
}

/** The loading placeholder, shaped like a real card so nothing jumps when the data arrives. */
export function JobCardSkeleton() {
  return (
    <Panel as="div" className="h-full">
      <div className="flex min-w-0 flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-6 w-16 rounded-full" />
        </div>
        <Skeleton className="h-6 w-3/4" />
        <Skeleton className="h-4 w-44" />
        <Skeleton className="h-4 w-20" />
      </div>
      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <Skeleton className="h-4 w-56" />
        <div className="flex flex-wrap gap-2">
          <Skeleton className="h-9 w-24 rounded-full" />
          <Skeleton className="h-9 w-36 rounded-full" />
        </div>
      </div>
    </Panel>
  );
}
