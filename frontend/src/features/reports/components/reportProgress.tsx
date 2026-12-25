import { CheckIcon, CircleAlertIcon, FileTextIcon, FileXIcon, MessageCircleOffIcon } from 'lucide-react';
import Link from 'next/link';
import type { ComponentProps } from 'react';

import { EmptyState } from '@/components/emptyState';
import { LinearProgress } from '@/components/linearProgress';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { StatusArt } from '@/components/statusArt';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { getProfileHref } from '../display';
import type { Report, ReportState } from '../types';
import { MakeAgainButton } from './makeAgainButton';

const BADGES: Record<
  Exclude<ReportState, 'ready'>,
  { label: string; variant: ComponentProps<typeof Badge>['variant'] }
> = {
  not_started: { label: 'Not started', variant: 'secondary' },
  in_progress: { label: 'In progress', variant: 'secondary' },
  needs_team: { label: 'Waits for your team', variant: 'warning' },
  preparing: { label: 'Being written', variant: 'secondary' },
  failed: { label: 'No report yet', variant: 'destructive' },
  no_answers: { label: 'No answers', variant: 'secondary' },
  removed: { label: 'Data removed', variant: 'secondary' },
};

/** Every page of a report that is not there to read. */
export function ReportProgress({ report }: { report: Report }) {
  const { state, name } = report;
  if (state === 'ready') return null;
  const { label, variant } = BADGES[state];
  return (
    <>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-x-3.5 gap-y-2">
            {name || 'Report'}
            <Badge variant={variant}>{label}</Badge>
          </span>
        }
        description={report.job.title}
        actions={
          <Button variant="outline" nativeButton={false} render={<Link href={getProfileHref(report)} />}>
            Open profile
          </Button>
        }
      />
      <Content report={report} />
    </>
  );
}

function Content({ report }: { report: Report }) {
  switch (report.state) {
    case 'preparing':
      return (
        <div className="relative flex flex-col items-center gap-4 overflow-hidden rounded-xl border bg-card px-6 py-12 text-center">
          <LinearProgress label="The report is being written" />
          <StatusArt icon={<FileTextIcon />} isPulsing />
          <div className="max-w-md space-y-1">
            <h2>We are writing the report</h2>
            <p className="text-muted-foreground">
              Every round is finished. This page shows the report by itself when it is ready. You can also leave and
              come back.
            </p>
          </div>
        </div>
      );
    case 'failed':
      return (
        <Panel tone="coral">
          <div className="flex items-start gap-4">
            <CircleAlertIcon aria-hidden className="size-7 shrink-0" />
            <div className="space-y-2">
              <h2>We could not make this report</h2>
              <p className="text-lg">The answers are safe.</p>
              {!report.can_make_again && <p>Ask someone who can create reports to try again.</p>}
            </div>
          </div>
          {report.can_make_again && (
            <div>
              <MakeAgainButton applicationId={report.id}>Try again</MakeAgainButton>
            </div>
          )}
        </Panel>
      );
    case 'no_answers':
      return (
        <EmptyState
          icon={<MessageCircleOffIcon />}
          title="There is nothing to report"
          description="The rounds ended without an answer, so there is no report and no score."
        />
      );
    case 'removed':
      return (
        <EmptyState
          icon={<FileXIcon />}
          title="This report was removed"
          description="The candidate's data was deleted, and the report with it."
        />
      );
    default:
      return <OpenRounds report={report} />;
  }
}

function OpenRounds({ report }: { report: Report }) {
  const { state, rounds } = report;
  const needsTeam = state === 'needs_team';
  return (
    <>
      <Panel tone={needsTeam ? 'sun' : 'mint'}>
        <h2>
          {needsTeam
            ? 'A round stopped and waits for you'
            : state === 'not_started'
              ? 'No round has started yet'
              : 'The report comes after the last round'}
        </h2>
        <p className="text-lg">
          {needsTeam ? `${report.next_action.text}. You can do this on the profile.` : 'AI writes it by itself then.'}
        </p>
        {(needsTeam || report.can_make_again) && (
          <div className="flex flex-wrap items-center gap-3">
            {needsTeam && (
              <Button nativeButton={false} render={<Link href={getProfileHref(report)} />}>
                Open profile
              </Button>
            )}
            {report.can_make_again && (
              <MakeAgainButton applicationId={report.id} variant="outline">
                Make a report from the finished rounds
              </MakeAgainButton>
            )}
          </div>
        )}
      </Panel>
      <SplitLayout>
        <section aria-labelledby="rounds-title" className="flex flex-col gap-4">
          <h2 id="rounds-title">Where they are now</h2>
          <ol className="flex flex-col gap-3">
            {rounds.map((round, index) => (
              <li key={round.step_id} className="flex items-center gap-3 rounded-xl bg-muted py-3 pr-5 pl-3">
                <span
                  aria-hidden
                  className={cn(
                    'grid size-9 shrink-0 place-items-center rounded-full bg-background font-bold tabular-nums',
                    round.finished && 'bg-primary text-primary-foreground',
                  )}
                >
                  {round.finished ? <CheckIcon className="size-5" /> : index + 1}
                </span>
                <span className="min-w-0 wrap-break-word">
                  <strong className="block">{round.name}</strong>
                  {round.left_out
                    ? 'Left out, so it does not count'
                    : round.finished
                      ? `Finished${round.minutes === null ? '' : `, ${round.minutes} min`}`
                      : 'Not finished yet'}
                </span>
              </li>
            ))}
          </ol>
        </section>
        <Panel as="aside" tone="mint">
          <h2>Why there is no total yet</h2>
          <p>We show the total when every round is done, so nobody is judged on half an interview.</p>
        </Panel>
      </SplitLayout>
    </>
  );
}
