import { isToday, isYesterday } from 'date-fns';
import { DownloadIcon, ScaleIcon } from 'lucide-react';
import Link from 'next/link';

import { BarList } from '@/components/barList';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { SplitLayout } from '@/components/splitLayout';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { Can } from '@/lib/rbac/can';

import { decisionLabels } from '../decisionLabels';
import type { DecisionInput } from '../schema';
import { getOverallPoints } from '../score';
import type { Report } from '../types';
import { DecisionForm } from './decisionForm';
import { InterviewReasons } from './interviewReasons';
import { ScoreTable } from './scoreTable';

type ReportViewProps = {
  report: Report;
  onDecide: (input: DecisionInput) => Promise<unknown>;
  onDownload: () => void;
};

function describeDay(iso: string): string {
  const date = new Date(iso);
  if (isToday(date)) return 'today';
  if (isYesterday(date)) return 'yesterday';
  return `on ${formatDay(iso)}`;
}

export function ReportView({ report, onDecide, onDownload }: ReportViewProps) {
  const { name, hints, reviewNotes, decision } = report;
  const score = Math.round(getOverallPoints(report.rounds));
  const path = `/reports/${encodeURIComponent(report.candidateId)}`;

  return (
    <>
      <PageHeader
        title={name}
        description={`${report.jobTitle}. Interviewed ${describeDay(report.finishedAt)}, ${report.minutes} minutes.`}
        actions={
          <>
            <Button type="button" variant="outline" onClick={onDownload}>
              <DownloadIcon aria-hidden />
              Download PDF
            </Button>
            <Button variant="outline" nativeButton={false} render={<Link href="/compare" />}>
              <ScaleIcon aria-hidden />
              Compare
            </Button>
          </>
        }
      />

      <Panel tone="mint" className="flex-row flex-wrap items-center gap-7">
        <ScoreRing percent={score} value={score} caption="of 100" label={`Overall score ${score} of 100`} size={168} />
        <div className="flex min-w-0 flex-[1_1_17.5rem] flex-col gap-2">
          <h2 className="text-[1.75rem] md:text-[1.75rem]">{report.headline}</h2>
          <p className="text-lg">{report.advice}</p>
        </div>
      </Panel>

      <SplitLayout>
        <div className="flex min-w-0 flex-col gap-8">
          <section aria-labelledby="score-title" className="flex flex-col gap-4">
            <h2 id="score-title">How the score adds up</h2>
            <ScoreTable rounds={report.rounds} />
          </section>
          <section aria-labelledby="reasons-title" className="flex flex-col gap-4">
            <h2 id="reasons-title">Interview, with reasons</h2>
            <InterviewReasons points={report.interviewPoints} />
          </section>
          <section aria-labelledby="discussion-title" className="flex flex-col gap-4">
            <h2 id="discussion-title">Group discussion, all {report.discussionPoints.length} points</h2>
            <BarList
              className="grid grid-cols-[repeat(auto-fit,minmax(min(18.75rem,100%),1fr))] gap-x-8 gap-y-3.5 panel:[&>li]:grid-cols-[8.75rem_minmax(0,1fr)_4rem]"
              items={report.discussionPoints.map((point) => ({
                key: point.name,
                label: point.name,
                percent: (point.score / 5) * 100,
                value: `${point.score} of 5`,
                barLabel: `${point.name} score`,
              }))}
            />
          </section>
        </div>

        <aside aria-label="Decision and notes" className="flex min-w-0 flex-col gap-4">
          <Panel aria-labelledby="decision-title">
            <h2 id="decision-title">Your decision</h2>
            <p>The AI gives evidence. You decide.</p>
            <Can
              permissions={['reports.decide']}
              fallback={
                <p>
                  <strong>{decision ? `Decided: ${decisionLabels[decision.value]}.` : 'Not decided yet.'}</strong>{' '}
                  {decision?.note}
                </p>
              }
            >
              <DecisionForm firstName={name.split(' ')[0]} decision={decision} onSubmit={onDecide} />
            </Can>
          </Panel>
          {hints.length > 0 && (
            <Panel tone="sun">
              <h2>Hints used: {hints.length}</h2>
              <p>{hints.join(' ')} The score already takes this into account.</p>
            </Panel>
          )}
          {reviewNotes.length > 0 && (
            <Panel>
              <h2>Needs review</h2>
              <p>{reviewNotes.join(' ')} This does not change the score.</p>
            </Panel>
          )}
          <section aria-label="Strengths and gaps" className="flex flex-col items-start gap-2">
            <h2>Strengths</h2>
            <p>{report.strengths}</p>
            <h2 className="mt-3">Gaps</h2>
            <p>{report.gaps}</p>
            {report.hasTranscript && <TextLink href={`${path}/transcript`}>Read the full transcript</TextLink>}
            {report.hasCodingTest && <TextLink href={`${path}/code`}>Read the coding test</TextLink>}
          </section>
        </aside>
      </SplitLayout>
    </>
  );
}
