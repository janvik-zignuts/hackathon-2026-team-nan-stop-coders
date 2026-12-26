'use client';

import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { Note } from '@/components/note';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';
import type { StepKind } from '@/lib/roundKind';

import { campaignsService } from '../../api/campaignsService';
import { useApproveRound, useReopenRound } from '../../api/hooks/useChangeRounds';
import { useFollowAllAi } from '../../api/hooks/useRounds';
import { count, getErrorText, getStepLabel } from '../../display';
import { openingSearchParams } from '../../searchParams';
import type { PositionRounds, Round } from '../../types';
import { AiGate, AskAi, isWorking } from './askAi';
import { DiscussionPanel } from './discussionPanel';
import { InterviewersPanel } from './interviewersPanel';
import { WithRounds, type PositionStepParts } from './positionParts';
import { Hints, NotYetNote } from './roundsStep';
import { useSetupNavigation } from './setupContext';
import { ProblemNotice, StepFooter, StepIntro } from './setupParts';
import { WorkTaskPanel } from './workTaskPanel';

/** What AI prepares for a round. It writes the questions of an interview during the interview. */
const CONTENT_WORDS: Record<Exclude<StepKind, 'interview'>, { first: string; again: string }> = {
  test: { first: 'Let AI write the questions', again: 'Want new questions?' },
  work_task: { first: 'Let AI write the task', again: 'Want another task?' },
  group_discussion: { first: 'Let AI write the discussion', again: 'Want another discussion?' },
};

/** What AI can be told about a work task: a number of coding problems, but not the other ways to hand it in. */
const PROBLEM_COUNTS = [
  { value: 'automatic', label: 'Automatic' },
  { value: '1', label: '1' },
  { value: '2', label: '2' },
  { value: '3', label: '3' },
] as const;
type ProblemCount = (typeof PROBLEM_COUNTS)[number]['value'];

/** Code was chosen in Rounds and has no problem yet. Without a number, AI could change it to another way. */
const needsProblem = ({ content }: Round) =>
  content?.kind === 'work_task' && content.submit_as.includes('code') && !content.code_tasks.length;

const hasContent = ({ content, test_questions }: Round) => !!content || test_questions.length > 0;

/** The questions or the task of each round, one round at a time. */
export function RoundsContentStep(parts: PositionStepParts) {
  return <WithRounds {...parts}>{(plan) => <Content {...parts} plan={plan} />}</WithRounds>;
}

function Content({ plan, ...parts }: PositionStepParts & { plan: PositionRounds }) {
  const { campaign, position, isReadOnly } = parts;
  const { goTo } = useSetupNavigation();
  const [params] = useQueryStates(openingSearchParams);
  const { rounds } = plan;
  const jobId = position.job_id;
  // Also the rounds that are not open: when AI finishes one, the campaign has a new version.
  useFollowAllAi(
    campaign.id,
    rounds.flatMap(({ writing_job, checking_job }) =>
      [writing_job, checking_job].flatMap((job) => (job && isWorking(job) ? [job.id] : [])),
    ),
  );

  const intro = <StepIntro title="Questions and tasks">Check each round. Then mark it as ready.</StepIntro>;
  if (!rounds.length || (!plan.rounds_approved && !isReadOnly)) {
    return (
      <>
        {intro}
        <EmptyState
          title={rounds.length ? 'Mark the rounds as ready first' : 'Add rounds first'}
          description="Then the questions and tasks can be prepared for each round."
          actions={
            <Button type="button" onClick={() => goTo('rounds', jobId)}>
              Go to rounds
            </Button>
          }
        />
      </>
    );
  }

  const round =
    rounds.find(({ id }) => id === params.round) ?? rounds.find(({ approved_at }) => !approved_at) ?? rounds[0];
  const empty = rounds.filter((item) => item.kind !== 'interview' && !hasContent(item) && !isWorking(item.writing_job));
  return (
    <>
      {intro}
      {!isReadOnly && empty.length > 1 && (
        <AskAi
          campaignId={campaign.id}
          title="Let AI write everything"
          label="Write all with AI"
          ask={() => campaignsService.suggestAllContent(campaign.id, jobId)}
          isAgain={false}
          loses="What you or your team changed is replaced. This cannot be undone."
          job={null}
        >
          AI writes the {count(empty.length, 'round')} that are still empty. You check everything afterwards.
        </AskAi>
      )}
      {rounds.length > 1 && (
        <FilterPills
          label="Round"
          value={round.id}
          onValueChange={(id) => goTo('questions', jobId, id)}
          options={rounds.map(({ id, name, approved_at }, index) => ({
            value: id,
            label: `${index + 1}. ${name}${approved_at ? ' (ready)' : ''}`,
          }))}
        />
      )}
      <AiGate campaignId={campaign.id} job={round.writing_job} title={`AI is writing ${round.name}`}>
        <RoundContent key={round.id} {...parts} plan={plan} round={round} />
      </AiGate>
    </>
  );
}

type RoundContentProps = PositionStepParts & { plan: PositionRounds; round: Round };

function RoundContent({ plan, round, ...parts }: RoundContentProps) {
  const { campaign, position, setup, isReadOnly } = parts;
  const { goNext, slots } = useSetupNavigation();
  const approve = useApproveRound(campaign.id);
  const reopen = useReopenRound(campaign.id);
  const { id: stepId, kind, name, approved_at } = round;
  const isReady = isReadOnly || !!approved_at;
  const isForm = kind === 'work_task' || kind === 'group_discussion';
  const isWritten = hasContent(round);
  const discussion = round.interview_setup?.group_discussion;
  const [chosenCount, setChosenCount] = useState<ProblemCount | null>(null);
  const problemCount = chosenCount ?? (needsProblem(round) ? '1' : 'automatic');

  const goOn = () => {
    const next = plan.rounds.find((item) => item.id !== stepId && !item.approved_at);
    goNext(isReadOnly ? undefined : next?.id);
  };

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="wrap-anywhere">{name}</h3>
        <Badge variant="secondary">{getStepLabel(round)}</Badge>
        <Badge variant={approved_at ? 'success' : 'warning'}>{approved_at ? 'Ready' : 'Not marked as ready'}</Badge>
        {approved_at && !isReadOnly && (
          <Button
            type="button"
            variant="link"
            className="h-auto p-0"
            disabled={reopen.isPending}
            onClick={() => reopen.mutate(stepId, { onError: (error) => notify.danger(getErrorText(error)) })}
          >
            Mark as not ready
          </Button>
        )}
      </div>
      {!round.can_run && <NotYetNote />}
      {!isReady && isWritten && round.problems.length > 0 && <Hints items={round.problems} />}
      {round.warnings.length > 0 && <Hints items={round.warnings} />}
      {discussion && (
        <Note>
          <strong>First, {discussion.minutes} minutes of group discussion:</strong>{' '}
          {discussion.topic || 'you choose the topic for each person'}. With{' '}
          {discussion.participants.length || discussion.participant_count} AI people. You can change it in Rounds. The
          interview comes after it.
        </Note>
      )}
      {round.interview_setup && (
        <InterviewersPanel
          campaignId={campaign.id}
          stepId={stepId}
          setup={round.interview_setup}
          canEdit={!isReadOnly}
        />
      )}
      {kind === 'interview' && (
        <Note>
          <strong>There are no questions to prepare.</strong> During the interview, AI writes each one for the job, its
          level, the person&rsquo;s resume and answers, and the interviewer who asks it.
        </Note>
      )}
      {!isReadOnly && kind !== 'interview' && (
        <AskAi
          campaignId={campaign.id}
          title={CONTENT_WORDS[kind][isWritten ? 'again' : 'first']}
          label={isWritten ? 'Write again with AI' : 'Write with AI'}
          ask={(replaceEdits) =>
            campaignsService.suggestContent(
              stepId,
              replaceEdits,
              problemCount === 'automatic' ? undefined : Number(problemCount),
            )
          }
          options={
            kind === 'work_task' && (
              <div className="flex flex-col gap-2">
                <p className="font-bold">Number of coding problems</p>
                <FilterPills
                  label="Number of coding problems"
                  value={problemCount}
                  onValueChange={setChosenCount}
                  options={PROBLEM_COUNTS}
                />
                <p>
                  {problemCount === 'automatic'
                    ? 'AI decides whether people write code, and how they hand it in. You can change it below.'
                    : 'People write and run the code in the browser. Plan about 20 minutes for each problem.'}
                </p>
              </div>
            )
          }
          isAgain={isWritten}
          loses="The content of this round that you or your team changed is replaced. This cannot be undone."
          job={round.writing_job}
        >
          {isWritten
            ? 'It replaces the content of this round only.'
            : 'AI writes it for the skills of this round. You check everything afterwards.'}
        </AskAi>
      )}
      {kind === 'work_task' ? (
        <WorkTaskPanel {...parts} round={round} onContinue={goOn} />
      ) : kind === 'group_discussion' ? (
        <DiscussionPanel {...parts} round={round} onContinue={goOn} />
      ) : kind === 'test' ? (
        slots.renderQuestions({
          campaignId: campaign.id,
          jobId: position.job_id,
          stepId,
          isLocked: setup.is_locked,
          canEdit: !isReadOnly,
        })
      ) : null}
      {/* A form has its own footer that saves first. */}
      {!isForm && (
        <>
          {approve.error && <ProblemNotice>{getErrorText(approve.error)}</ProblemNotice>}
          <StepFooter
            label={isReady ? 'Continue' : 'Mark as ready and continue'}
            onContinue={() => (isReady ? goOn() : approve.mutate(stepId, { onSuccess: goOn }))}
            isBusy={approve.isPending}
            hasSaveState={false}
          />
        </>
      )}
    </div>
  );
}
