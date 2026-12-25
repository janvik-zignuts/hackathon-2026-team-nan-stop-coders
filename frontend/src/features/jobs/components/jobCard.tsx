import Link from 'next/link';

import { Illustration } from '@/components/illustration';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import { fieldDisplay } from '../fieldDisplay';
import type { Job } from '../types';

export function JobCard({ job, fieldName }: { job: Job; fieldName: string }) {
  const { illustration, tone } = fieldDisplay[job.field];
  const isDraft = job.status === 'draft';
  return (
    <Panel as="article" tone={tone} className="h-full">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-2">
          <p className="flex flex-wrap items-center gap-2">
            {fieldName}
            <Badge variant="plain">{isDraft ? 'Draft' : 'Open'}</Badge>
          </p>
          <h2 className="break-words">{job.title}</h2>
          <p>{job.experience} of experience</p>
        </div>
        <Illustration name={illustration} className="max-sm:w-20" />
      </div>
      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <strong className="tabular-nums">
          {isDraft
            ? 'Add a job description to finish'
            : `${job.candidateCount} ${job.candidateCount === 1 ? 'candidate' : 'candidates'}, ${job.completedCount} completed`}
        </strong>
        <Button
          variant="outline"
          nativeButton={false}
          render={
            <Link
              href={
                isDraft
                  ? `/positions/new?${new URLSearchParams({ draft: job.id })}`
                  : `/candidates?${new URLSearchParams({ q: job.title })}`
              }
            />
          }
        >
          {isDraft ? 'Finish setup' : 'View candidates'}
          <span className="sr-only"> for {job.title}</span>
        </Button>
      </div>
    </Panel>
  );
}
