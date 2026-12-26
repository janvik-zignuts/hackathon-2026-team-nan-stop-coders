'use client';

import { CheckIcon, LightbulbIcon, MessageCircleIcon, PrinterIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import { LinearProgress } from '@/components/linearProgress';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { getStageDisplay } from '@/lib/candidateStage';
import { formatDateTime } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { getAnswerId } from '../answerItems';
import { useMarkReviewed } from '../api/hooks/useMarkReviewed';
import { getProfileHref } from '../display';
import type { AnswerRef, Report, ReportReason } from '../types';
import { AnswerList, type AnswerFilter } from './answerList';
import { CameraCheckList } from './cameraCheckList';
import { CheckList } from './checkList';
import { DecisionPanel } from './decisionPanel';
import { DiscussionPoints } from './discussionPoints';
import { MakeAgainButton } from './makeAgainButton';
import { PointList } from './pointList';
import { ScoreBreakdown } from './scoreBreakdown';
import { SkillList } from './skillList';

type AnswersState = { isOpen: boolean; filter: AnswerFilter; target: { id: string } | null };

/** A report that is ready to read. */
export function ReportView({ report, onPrint }: { report: Report; onPrint: () => void }) {
  const { text, skills, rounds, marks_hidden: marksHidden, camera_checks: cameraChecks = [] } = report;
  const checksToReview = cameraChecks.reduce(
    (sum, { unreviewed_count }) => sum + unreviewed_count,
    report.checks_to_review,
  );
  const hasCameraNotes = cameraChecks.some(({ counts }) => counts.length > 0);
  const hasChecks = report.checks.length > 0 || report.hints_used > 0;
  const [answers, setAnswers] = useState<AnswersState>({ isOpen: false, filter: 'all', target: null });

  const openAnswer = (answer: AnswerRef) => {
    const id = getAnswerId(answer);
    if (id) setAnswers({ isOpen: true, filter: 'all', target: { id } });
  };
  const toReasonItems = (reasons: ReportReason[]) =>
    reasons.map((reason, index) => ({
      key: `${index}-${reason.text}`,
      content: (
        <>
          {reason.text}
          {getAnswerId(reason) && (
            <Button
              type="button"
              variant="link"
              className="ml-1 h-auto p-0 align-baseline print:hidden"
              onClick={() => openAnswer(reason)}
            >
              Read the answer
              <span className="sr-only">: {reason.text}</span>
            </Button>
          )}
        </>
      ),
    }));
  const toItems = (lines: string[]) => lines.map((line, index) => ({ key: `${index}-${line}`, content: line }));

  const hasDiscussion = !marksHidden && rounds.some(({ kind, parts }) => parts || kind === 'group_discussion');
  const sections = [
    ...(skills.length ? [{ href: '#skills', label: 'Skills' }] : []),
    { href: '#decision', label: 'Your decision' },
    { href: '#checks', label: `Interview checks${checksToReview ? ` (${checksToReview})` : ''}` },
    { href: '#answers', label: 'Questions and answers' },
  ];

  return (
    <>
      <ReportHeader report={report} onPrint={onPrint} />

      {report.is_updating && (
        <div className="relative overflow-hidden rounded-lg bg-muted px-4 py-3">
          <LinearProgress label="A new report is being written" />
          <p>We are writing a new report. You can read this one until it is ready.</p>
        </div>
      )}
      {text?.is_outdated && !report.is_updating && (
        <Panel tone="sun" aria-label="This report is out of date" className="flex-row flex-wrap items-center gap-4">
          <div className="min-w-0 flex-[1_1_18rem] space-y-1">
            <h2>Something changed since this report</h2>
            <p>The scores below are up to date. The text was written before the change.</p>
          </div>
          {report.can_make_again && <MakeAgainButton applicationId={report.id} />}
        </Panel>
      )}

      {marksHidden ? (
        <Panel tone="mint">
          <h2>Rate first, then see the AI score</h2>
          <p className="text-lg">Your own view counts most when the AI has not changed it.</p>
          <div>
            <Button nativeButton={false} render={<Link href={getProfileHref(report)} />}>
              Rate on the profile
            </Button>
          </div>
        </Panel>
      ) : (
        <Summary report={report} />
      )}

      <nav aria-label="Parts of this report" className="flex flex-wrap gap-2 print:hidden">
        {sections.map(({ href, label }) => (
          <Button key={href} variant="outline" nativeButton={false} render={<a href={href} />}>
            {label}
          </Button>
        ))}
      </nav>

      {!marksHidden && (
        <SplitLayout>
          <section id="skills" aria-labelledby="skills-title" className="flex scroll-mt-24 flex-col gap-2">
            <h2 id="skills-title">Skills</h2>
            {skills.length ? (
              <>
                <SkillList skills={skills} onOpenAnswer={openAnswer} />
                <p className="text-sm text-muted-foreground">
                  Levels go from 1, not shown yet, to 5, strong. They describe the answers, not the person.
                  {skills.some((skill) => skill.no_evidence) && ' Not tested is not a weakness.'}
                </p>
              </>
            ) : (
              <p className="text-muted-foreground">There are no skills to show.</p>
            )}
          </section>
          <ScoreBreakdown rounds={rounds} total={report.score?.total ?? null} />
        </SplitLayout>
      )}

      {hasDiscussion && <DiscussionPoints applicationId={report.id} />}

      {text && (
        <div className="grid gap-8 panel:grid-cols-2 panel:gap-x-10">
          <PointList title="Strengths" icon={<CheckIcon />} items={toReasonItems(text.strengths)} />
          <PointList title="Areas to explore" icon={<LightbulbIcon />} items={toReasonItems(text.to_explore)} />
          <PointList title="Questions to ask next" icon={<MessageCircleIcon />} items={toItems(text.next_questions)} />
          <PointList title="Next steps" items={toItems(report.next_steps)} />
        </div>
      )}
      {report.limitations.length > 0 && (
        <Panel tone="muted" aria-labelledby="limits-title">
          <h2 id="limits-title">What AI could not judge</h2>
          <ul className="list-disc space-y-1 pl-5">
            {report.limitations.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </Panel>
      )}

      <DecisionPanel report={report} />

      <section id="checks" aria-labelledby="checks-title" className="flex scroll-mt-24 flex-col gap-4">
        <div>
          <h2 id="checks-title">Interview checks</h2>
          <p className="text-muted-foreground">What we noted while the rounds ran. It proves nothing by itself.</p>
        </div>
        {/* "Nothing was noted" would be wrong beside notes of the camera. */}
        {(hasChecks || !hasCameraNotes) && <CheckList checks={report.checks} hints_used={report.hints_used} />}
        {cameraChecks.length > 0 && <CameraCheckList report={report} checks={cameraChecks} />}
      </section>

      <section id="answers" aria-labelledby="answers-title" className="flex scroll-mt-24 flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="answers-title">Questions and answers</h2>
          <Button
            type="button"
            variant="outline"
            className="print:hidden"
            aria-expanded={answers.isOpen}
            onClick={() => setAnswers({ isOpen: !answers.isOpen, filter: 'all', target: null })}
          >
            {answers.isOpen ? 'Hide the answers' : 'Show the answers'}
          </Button>
        </div>
        {answers.isOpen ? (
          <AnswerList
            applicationId={report.id}
            skillNames={new Map(skills.map((skill) => [skill.skill_id, skill.name]))}
            filter={answers.filter}
            onFilterChange={(filter) => setAnswers({ isOpen: true, filter, target: null })}
            target={answers.target}
          />
        ) : (
          <p className="text-muted-foreground">The candidate&apos;s history shows who opened the answers.</p>
        )}
      </section>
    </>
  );
}

function ReportHeader({ report, onPrint }: { report: Report; onPrint: () => void }) {
  const markReviewed = useMarkReviewed();
  const { stage, rounds, reviewed_at: reviewedAt } = report;
  const minutes = rounds.reduce((sum, round) => sum + (round.left_out ? 0 : (round.minutes ?? 0)), 0);
  const facts = [
    { label: 'Finished', value: report.finished_at && formatDateTime(report.finished_at) },
    { label: 'Time', value: minutes > 0 && `${minutes} min` },
    {
      label: 'Questions answered',
      value: report.questions_total > 0 && `${report.questions_answered} of ${report.questions_total}`,
    },
    {
      label: 'Reviewed',
      value: reviewedAt && [report.reviewed_by, formatDateTime(reviewedAt)].filter(Boolean).join(', '),
    },
  ].filter(({ value }) => value);

  return (
    <div className="flex flex-col gap-3">
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-x-3.5 gap-y-2">
            {report.name}
            <Badge variant={getStageDisplay(stage).variant}>{getStageDisplay(stage).label}</Badge>
            {report.on_hold && <Badge variant="warning">On hold</Badge>}
            {reviewedAt && (
              <Badge variant="success">
                <CheckIcon aria-hidden />
                Reviewed
              </Badge>
            )}
          </span>
        }
        description={report.job.title}
        actions={
          <div className="flex flex-wrap items-center gap-3 print:hidden">
            <Button variant="ghost" nativeButton={false} render={<Link href={getProfileHref(report)} />}>
              Open profile
            </Button>
            {/* The API makes no PDF yet. The browser's print window can save one. */}
            <Button type="button" variant="outline" onClick={onPrint}>
              <PrinterIcon aria-hidden />
              Print or save as PDF
            </Button>
            {report.allowed.can_update && !reviewedAt && (
              <Button
                type="button"
                disabled={markReviewed.isPending}
                onClick={() =>
                  markReviewed.mutate(report.id, {
                    onSuccess: () => notify.success('Marked as reviewed.'),
                    onError: (error) => notify.danger(error.message),
                  })
                }
              >
                <CheckIcon aria-hidden />
                Mark as reviewed
              </Button>
            )}
          </div>
        }
      />
      <dl className="flex flex-wrap gap-x-7 gap-y-1 tabular-nums">
        {facts.map(({ label, value }) => (
          <div key={label} className="flex gap-2">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="font-bold">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Summary({ report: { id, text, score, can_make_again: canMakeAgain } }: { report: Report }) {
  const total = score?.total ?? null;
  return (
    <Panel tone="mint" aria-label="Summary" className="flex-row flex-wrap items-center gap-7">
      <ScoreRing
        percent={total ?? 0}
        value={total ?? '–'}
        caption={total === null ? 'no total yet' : 'of 100'}
        label={total === null ? 'There is no overall score yet' : `Overall score ${total} of 100`}
        size={140}
      />
      <div className="flex min-w-0 flex-[1_1_17.5rem] flex-col items-start gap-2 wrap-break-word">
        {text?.headline && <h2 className="text-[1.75rem] md:text-[1.75rem]">{text.headline}</h2>}
        {text?.summary && <p className="text-lg">{text.summary}</p>}
        {text && <p>{text.note}</p>}
        {text?.is_simulated && <p>Demo mode: this text was made from the scores, without AI.</p>}
        {/* An outdated report has the button in its own notice. */}
        {canMakeAgain && !text?.is_outdated && <MakeAgainButton applicationId={id} variant="ghost" />}
      </div>
    </Panel>
  );
}
