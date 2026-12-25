import { BanIcon, RotateCcwIcon, Undo2Icon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { LineList } from '@/components/lineList';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { RowMenu, RowMenuItem } from '@/components/rowActions';
import { ScoreRing } from '@/components/scoreRing';
import { Badge } from '@/components/ui/badge';

import type { OpenDialog } from '../dialog';
import { ATTEMPT_STATES, countOf, NOT_ASKED, STEP_NAMES } from '../labels';
import { canChange, canLeaveOut, canOfferSecondTry } from '../rules';
import type { Report, StepResult } from '../types';

type ScorePanelsProps = { report: Report; onOpenDialog: OpenDialog };

/** The score, how it adds up, and what each skill showed. */
export function ScorePanels({ report, onOpenDialog }: ScorePanelsProps) {
  return (
    <>
      <ScoreSummary report={report} />
      <StepsTable report={report} onOpenDialog={onOpenDialog} />
      {report.skills.length > 0 && <SkillsPanel report={report} />}
    </>
  );
}

function ScoreSummary({ report: { score, marks_hidden, steps } }: { report: Report }) {
  if (marks_hidden) return <Note>Rate first, then you see the scores. This keeps your view your own.</Note>;

  const total = score?.total ?? null;
  const below = steps
    .filter(({ below_pass_mark }) => below_pass_mark)
    .map(({ kind }) => STEP_NAMES[kind].toLowerCase());
  return (
    <Panel tone="mint" aria-labelledby="score-title" className="flex-row flex-wrap items-center gap-6">
      {total !== null && (
        <ScoreRing percent={total} value={total} caption="of 100" label={`Overall score: ${total} of 100`} />
      )}
      <div className="flex min-w-0 flex-[1_1_15rem] flex-col gap-2">
        <h2 id="score-title">
          {total !== null
            ? 'Overall score'
            : score?.status === 'incomplete'
              ? 'The score is not complete yet'
              : 'No score yet'}
        </h2>
        <p>
          {total !== null
            ? 'A help for your decision. It never moves anyone by itself.'
            : steps.some(({ not_asked, left_out }) => not_asked && !left_out)
              ? 'Some questions were not asked because the time ran out, so the interview has no score. This is not a zero.'
              : 'It shows when every step is finished and every answer has a mark.'}
        </p>
        {below.length > 0 && <p>Below your pass mark in the {below.join(' and the ')}.</p>}
      </div>
    </Panel>
  );
}

function getStepStatus(report: Report, step: StepResult): string {
  if (step.left_out) return 'Left out';
  const attempts = report.attempts.filter(({ step_id }) => step_id === step.step_id);
  const latest = attempts.sort((a, b) => b.number - a.number)[0];
  if (report.second_tries.some(({ step_id }) => step_id === step.step_id)) return 'Second try offered';
  if (step.answers_to_mark && !report.marks_hidden) return `${countOf(step.answers_to_mark, 'answer')} to mark`;
  return latest ? ATTEMPT_STATES[latest.state] : 'Not started';
}

function StepsTable({ report, onOpenDialog }: ScorePanelsProps) {
  const counting = report.steps.filter(({ left_out }) => !left_out);
  const allWeight = counting.reduce((sum, { weight }) => sum + weight, 0);
  /** What is left out goes to the other step. The API counts all steps the same when no step has a weight. */
  const getShare = ({ weight, left_out }: StepResult) =>
    left_out ? 0 : allWeight ? (weight / allWeight) * 100 : 100 / counting.length;

  const columns: DataTableColumn<StepResult>[] = [
    {
      id: 'step',
      header: 'Step',
      isRowHeader: true,
      cell: ({ kind, minutes, left_out_reason, left_out_by }) => (
        <>
          {STEP_NAMES[kind]}
          <span className="block font-normal text-muted-foreground">{minutes} minutes</span>
          {left_out_reason && (
            <span className="block font-normal wrap-anywhere">
              Left out{left_out_by && ` by ${left_out_by}`}: {left_out_reason}
            </span>
          )}
        </>
      ),
    },
    { id: 'status', header: 'Status', cell: (step) => getStepStatus(report, step) },
    {
      id: 'score',
      header: 'Score',
      align: 'end',
      cell: ({ score, pass_mark, below_pass_mark, not_asked, left_out }) => (
        <span className="tabular-nums">
          {score === null ? (not_asked && !left_out ? 'No score' : '—') : `${score} of 100`}
          {not_asked > 0 && !left_out && (
            <span className="block text-sm whitespace-normal">
              {countOf(not_asked, 'question')}: {NOT_ASKED.toLowerCase()}
            </span>
          )}
          {below_pass_mark && <span className="block text-sm">Pass mark {pass_mark}</span>}
        </span>
      ),
    },
    {
      id: 'share',
      header: 'Counts for',
      align: 'end',
      cell: (step) => <span className="tabular-nums">{Math.round(getShare(step))}%</span>,
    },
    {
      id: 'points',
      header: 'Points',
      align: 'end',
      cell: (step) => (
        <span className="font-bold tabular-nums">
          {step.score === null || step.left_out ? '—' : ((step.score * getShare(step)) / 100).toFixed(1)}
        </span>
      ),
    },
    ...(canChange(report)
      ? [
          {
            id: 'actions',
            header: 'Actions',
            align: 'end' as const,
            isActions: true,
            cell: (step: StepResult) => <StepMenu report={report} step={step} onOpenDialog={onOpenDialog} />,
          },
        ]
      : []),
  ];

  return (
    <section aria-labelledby="steps-title" className="flex flex-col gap-4">
      <h2 id="steps-title">How the score adds up</h2>
      <DataTable
        caption="Steps and their scores"
        columns={columns}
        data={report.steps}
        getRowId={({ step_id }) => step_id}
        stackWhenNarrow
        emptyState={<EmptyState title="This campaign has no steps" />}
      />
    </section>
  );
}

function StepMenu({ report, step, onOpenDialog }: ScorePanelsProps & { step: StepResult }) {
  const leaveOut = canLeaveOut(report, step);
  const secondTry = canOfferSecondTry(report, step);
  if (!step.left_out && !leaveOut && !secondTry) return null;
  return (
    <RowMenu label={`Actions for the ${STEP_NAMES[step.kind].toLowerCase()}`}>
      {step.left_out && (
        <RowMenuItem icon={<Undo2Icon />} onClick={() => onOpenDialog({ kind: 'countAgain', step })}>
          Count it again
        </RowMenuItem>
      )}
      {secondTry && (
        <RowMenuItem icon={<RotateCcwIcon />} onClick={() => onOpenDialog({ kind: 'secondTry', step })}>
          Offer a second try
        </RowMenuItem>
      )}
      {leaveOut && (
        <RowMenuItem icon={<BanIcon />} onClick={() => onOpenDialog({ kind: 'leaveOut', step })}>
          Leave it out
        </RowMenuItem>
      )}
    </RowMenu>
  );
}

function SkillsPanel({ report }: { report: Report }) {
  return (
    <Panel aria-labelledby="skills-title">
      <h2 id="skills-title">Skills, with reasons</h2>
      <LineList>
        {report.skills.map(({ skill_id, name, score, group, no_evidence, quote, question }) => (
          <li key={skill_id} className="flex flex-col gap-2">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h3 className="min-w-0 wrap-anywhere">{name}</h3>
              {group && (
                <Badge variant={group === 'strength' ? 'success' : 'sun'}>
                  {group === 'strength' ? 'Strength' : 'Ask more about this'}
                </Badge>
              )}
              <span className="ml-auto font-bold tabular-nums">{score === null ? 'No score' : `${score} of 100`}</span>
            </div>
            {score !== null && <ProgressBar value={score} label={`${name}: ${score} of 100`} />}
            {no_evidence && <p className="text-muted-foreground">No answer shows this skill yet.</p>}
            {quote && (
              <figure className="flex flex-col gap-1">
                <blockquote className="wrap-anywhere">“{quote}”</blockquote>
                {question && (
                  <figcaption className="wrap-anywhere text-muted-foreground">Answer to: {question}</figcaption>
                )}
              </figure>
            )}
          </li>
        ))}
      </LineList>
    </Panel>
  );
}
