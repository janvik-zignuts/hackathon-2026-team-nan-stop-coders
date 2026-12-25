import Link from 'next/link';

import { Illustration, type IllustrationName } from '@/components/illustration';
import { Panel, type PanelTone } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { employmentLabels } from '@/lib/employmentType';
import { plural } from '@/lib/plural';
import { Can } from '@/lib/rbac/can';

import { experienceText, jobStatusLabels } from '../display';
import type { JobListItem, JobStatus } from '../types';

const looks: Record<JobStatus, { tone: PanelTone; illustration: IllustrationName }> = {
  active: { tone: 'mint', illustration: 'field-it' },
  draft: { tone: 'coral', illustration: 'field-commerce' },
  closed: { tone: 'muted', illustration: 'field-marketing' },
};

export function JobCard({ job }: { job: JobListItem }) {
  const { tone, illustration } = looks[job.status];
  const title = job.title || 'Untitled position';
  const details = [
    job.employment_type && employmentLabels[job.employment_type],
    experienceText(job.experience_min, job.experience_max),
    plural(job.openings, 'opening'),
  ];
  return (
    <Panel as="article" tone={tone} className="h-full">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-2">
          <p className="flex flex-wrap items-center gap-2">
            {job.department}
            <Badge variant="plain">{jobStatusLabels[job.status]}</Badge>
          </p>
          <h2 className="wrap-break-word">{title}</h2>
          <p>{details.filter(Boolean).join(', ')}</p>
        </div>
        <Illustration name={illustration} className="max-sm:w-20" />
      </div>
      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <strong className="tabular-nums">{plural(job.active_applications, 'candidate')} in progress</strong>
        <Can permissions={['candidates.read']}>
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href={`/candidates?${new URLSearchParams({ job: job.id })}`} />}
          >
            View candidates
            <span className="sr-only"> for {title}</span>
          </Button>
        </Can>
      </div>
    </Panel>
  );
}
