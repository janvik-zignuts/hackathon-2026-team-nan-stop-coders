'use client';

import { CircleCheckIcon, LoaderCircleIcon } from 'lucide-react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { usePrepareJobs } from '../../api/hooks/usePrepareJobs';
import { errorText, stepLabels } from '../../display';
import type { CampaignJob, Preparation } from '../../types';

export type JobToPrepare = { job: CampaignJob; preparation: Preparation };

const STATUS_TEXTS: Record<Exclude<Preparation, 'ready'>, string> = {
  none: 'Not prepared yet.',
  working: 'AI is preparing it. This can take a few minutes, and you can leave this page.',
  failed: 'AI could not prepare it. Try again.',
};

/** What AI makes from each job description: the test and the interview. Nobody fills them in by hand. */
export function PreparationPanel({ campaignId, jobs }: { campaignId: string; jobs: JobToPrepare[] }) {
  const prepare = usePrepareJobs(campaignId);

  return (
    <Panel tone="mint" aria-labelledby="preparation-title">
      <h2 id="preparation-title">Test and interview</h2>
      <p>AI writes the questions of each job from its description. You do not have to add any.</p>
      <ul className="flex flex-col gap-2">
        {jobs.map(({ job, preparation }) => {
          const title = job.title || 'Untitled job';
          const canStart = preparation === 'none' || preparation === 'failed';
          return (
            <li
              key={job.job_id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card p-3 text-foreground"
            >
              <div className="min-w-0 wrap-break-word">
                <strong>{title}</strong>
                <p role="status" className="flex items-center gap-2">
                  {preparation === 'working' && (
                    <LoaderCircleIcon aria-hidden className="size-4 shrink-0 animate-spin motion-reduce:animate-none" />
                  )}
                  {preparation === 'ready' && (
                    <CircleCheckIcon aria-hidden className="size-4 shrink-0 text-success-foreground" />
                  )}
                  {preparation === 'ready'
                    ? `Ready. ${job.steps.map((step) => `${stepLabels[step.kind] ?? 'Round'}, ${step.minutes} minutes`).join('. ')}`
                    : STATUS_TEXTS[preparation]}
                </p>
              </div>
              {canStart && (
                <Button
                  type="button"
                  variant="outline"
                  disabled={prepare.isPending}
                  onClick={() => prepare.mutate([job.job_id], { onError: (error) => notify.danger(errorText(error)) })}
                >
                  {preparation === 'failed' ? 'Try again' : 'Prepare'}
                  <span className="sr-only">: {title}</span>
                </Button>
              )}
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}
