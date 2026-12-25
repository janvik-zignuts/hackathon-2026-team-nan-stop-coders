'use client';

import { ListChecksIcon } from 'lucide-react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { Skeleton } from '@/components/ui/skeleton';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useQuestions } from '../api/hooks/useQuestions';
import { useQuestionSetup } from '../api/hooks/useQuestionSetup';
import type { InterviewQuestion, QuestionRound, TestQuestion } from '../types';
import { InterviewQuestionsPanel } from './interviewQuestionsPanel';
import { TestQuestionsPanel } from './testQuestionsPanel';

type CampaignQuestionsSectionProps = {
  campaignId: string;
  jobId: string;
  /** Shows only the questions of this round. Without it, every round with questions gets its own card. */
  stepId?: string;
  isLocked: boolean;
  canEdit: boolean;
};

const TITLES: Record<string, string> = { test: 'Test questions', interview: 'Interview questions' };

/** The questions of one position in a campaign: one step of the campaign's setup. */
export function CampaignQuestionsSection(props: CampaignQuestionsSectionProps) {
  const { can } = usePermissions();
  // The list holds the correct answers, so the API gives it only to people who may change the campaign.
  if (!can('campaigns.update')) {
    return <Note>Only people who can edit campaigns see the questions.</Note>;
  }
  // The key starts it again for another position, so no pop-up stays open with the old one.
  return <Questions key={`${props.jobId}:${props.stepId ?? ''}`} {...props} />;
}

function Questions({ campaignId, jobId, stepId, isLocked, canEdit }: CampaignQuestionsSectionProps) {
  const questions = useQuestions(campaignId, jobId);
  const setup = useQuestionSetup(campaignId, jobId);

  return (
    <AsyncContent
      data={questions.data && setup.data ? { ...questions.data, ...setup.data } : undefined}
      error={questions.error ?? setup.error}
      onRetry={() => {
        if (questions.error) void questions.refetch();
        if (setup.error) void setup.refetch();
      }}
      loadingLabel="Loading questions…"
      skeleton={<CampaignQuestionsSkeleton />}
    >
      {({ test_questions, interview_questions, locked, skills, rounds, isLive, isFinalised, isPrepared }) => {
        const isReadOnly = isLocked || locked;
        const canChange = canEdit && !isReadOnly && (!isFinalised || isLive);
        const shared = { campaignId, skills, isPrepared, canChange, canAskAi: canChange && !isLive };
        const shown = stepId ? rounds.filter(({ id }) => id === stepId) : rounds;
        const known = new Set(rounds.map(({ id }) => id));
        const isLeftOver = ({ step_id }: { step_id: string | null }) => !stepId && (!step_id || !known.has(step_id));
        const leftOverTest = test_questions.filter(isLeftOver);
        const leftOverInterview = interview_questions.filter(isLeftOver);
        const titleOf = ({ kind, name }: QuestionRound) =>
          shown.filter((round) => round.kind === kind).length > 1 && name ? name : TITLES[kind];

        const testPanel = (questions: TestQuestion[], round?: QuestionRound) => (
          <TestQuestionsPanel
            {...shared}
            key={round?.id ?? 'left-over-test'}
            jobId={jobId}
            round={round}
            title={round ? titleOf(round) : 'Test questions without a round'}
            questions={questions}
            total={test_questions.length}
          />
        );
        const interviewPanel = (questions: InterviewQuestion[], round?: QuestionRound) => (
          <InterviewQuestionsPanel
            {...shared}
            key={round?.id ?? 'left-over-interview'}
            round={round}
            title={round ? titleOf(round) : 'Interview questions without a round'}
            questions={questions}
            total={interview_questions.length}
          />
        );

        return (
          <div className="flex flex-col gap-6">
            {isReadOnly ? (
              <Note>
                These questions can no longer change, because someone has applied or was invited, or the campaign is
                closed. Everyone gets the same ones.
              </Note>
            ) : (
              isFinalised && !isLive && <Note>This position is finalised. Reopen it to change its questions.</Note>
            )}
            {shown.map((round) =>
              round.kind === 'test'
                ? testPanel(
                    test_questions.filter(({ step_id }) => step_id === round.id),
                    round,
                  )
                : interviewPanel(
                    interview_questions.filter(({ step_id }) => step_id === round.id),
                    round,
                  ),
            )}
            {leftOverTest.length > 0 && testPanel(leftOverTest)}
            {leftOverInterview.length > 0 && interviewPanel(leftOverInterview)}
            {!shown.length && !leftOverTest.length && !leftOverInterview.length && (
              <EmptyState
                icon={<ListChecksIcon />}
                title="No round with questions"
                description="Only online tests and AI interviews have questions. Add one of these rounds first."
              />
            )}
          </div>
        );
      }}
    </AsyncContent>
  );
}

/** The same two cards as the section, for the route fallback too. */
export function CampaignQuestionsSkeleton() {
  return (
    <div className="flex flex-col gap-6">
      {[3, 2].map((rows) => (
        <Panel as="div" key={rows}>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex flex-col gap-2">
              <Skeleton className="h-7 w-48" />
              <Skeleton className="h-4 w-64 max-w-full" />
            </div>
            <Skeleton className="h-11 w-44 rounded-full" />
          </div>
          {Array.from({ length: rows }, (_, index) => (
            <div key={index} className="flex flex-col gap-3 rounded-lg border p-5">
              <Skeleton className="h-4 w-4/5" />
              <Skeleton className="h-4 w-52 max-w-full" />
              <Skeleton className="h-11 w-24 self-end rounded-full" />
            </div>
          ))}
        </Panel>
      ))}
    </div>
  );
}
