'use client';

import { useQueryStates } from 'nuqs';

import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { campaignsService } from '../../api/campaignsService';
import { useApproveRound, useReopenRound } from '../../api/hooks/useChangeRounds';
import { useFollowAllAi } from '../../api/hooks/useRounds';
import { getErrorText, STEP_LABELS } from '../../display';
import { setupSearchParams } from '../../searchParams';
import { canAskAi, isLive } from '../../setupSteps';
import type { PositionRounds, Round } from '../../types';
import { AiGate, AskAi, isWorking } from './askAi';
import { InterviewersPanel } from './interviewersPanel';
import { WithRounds, type PositionStepParts } from './positionParts';
import { Hints, NotYetNote } from './roundsStep';
import { useSetupNavigation } from './setupContext';
import { ProblemNotice, StepFooter, StepIntro } from './setupParts';

/** The questions of each round, one round at a time. */
export function RoundsContentStep(parts: PositionStepParts) {
  return <WithRounds {...parts}>{(plan) => <Content {...parts} plan={plan} />}</WithRounds>;
}

function Content({ plan, ...parts }: PositionStepParts & { plan: PositionRounds }) {
  const { campaign, position, isReadOnly } = parts;
  const { goTo } = useSetupNavigation();
  const [params] = useQueryStates(setupSearchParams);
  const { rounds } = plan;
  const jobId = position.job_id;
  // Also the rounds that are not open: when AI finishes one, the campaign has a new version.
  useFollowAllAi(
    campaign.id,
    rounds.flatMap(({ writing_job: job }) => (job && isWorking(job) ? [job.id] : [])),
  );

  const intro = (
    <StepIntro title="Questions">Check the questions of each round. Then mark the round as ready.</StepIntro>
  );
  if (!rounds.length || (!plan.rounds_approved && !isReadOnly)) {
    return (
      <>
        {intro}
        <EmptyState
          title={rounds.length ? 'Mark the rounds as ready first' : 'Add rounds first'}
          description="Then the questions can be prepared for each round."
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
  return (
    <>
      {intro}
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

function RoundContent({ campaign, position, setup, isReadOnly, plan, round }: RoundContentProps) {
  const { goNext, slots } = useSetupNavigation();
  const approve = useApproveRound(campaign.id);
  const reopen = useReopenRound(campaign.id);
  const { id: stepId, kind, name, approved_at } = round;
  const isReady = isReadOnly || !!approved_at;
  const hasQuestions = round.test_questions.length + round.interview_questions.length > 0;

  const goOn = () => {
    const next = plan.rounds.find((item) => item.id !== stepId && !item.approved_at);
    goNext(isReadOnly ? undefined : next?.id);
  };

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="wrap-anywhere">{name}</h3>
        <Badge variant="secondary">{STEP_LABELS[kind]}</Badge>
        <Badge variant={approved_at ? 'success' : 'warning'}>{approved_at ? 'Ready' : 'Not marked as ready'}</Badge>
        {approved_at && !isReadOnly && !isLive(campaign, position) && (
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
      {!isReady && (hasQuestions || !round.can_run) && round.problems.length > 0 && <Hints items={round.problems} />}
      {round.warnings.length > 0 && <Hints items={round.warnings} />}
      {round.interview_setup && (
        <InterviewersPanel
          campaignId={campaign.id}
          stepId={stepId}
          setup={round.interview_setup}
          canEdit={!isReadOnly}
        />
      )}
      {round.can_run && (
        <>
          {canAskAi(campaign, position, setup) && (
            <AskAi
              campaignId={campaign.id}
              title={hasQuestions ? 'Want new questions?' : 'Let AI write the questions'}
              label={hasQuestions ? 'Write again with AI' : 'Write with AI'}
              ask={(replaceEdits) => campaignsService.suggestContent(stepId, replaceEdits)}
              isAgain={hasQuestions}
              loses="The questions of this round that you or your team changed are replaced. This cannot be undone."
              job={round.writing_job}
            >
              {hasQuestions
                ? 'It replaces the questions of this round only.'
                : 'AI writes them for the skills of this round. You check everything afterwards.'}
            </AskAi>
          )}
          {slots.renderQuestions({
            campaignId: campaign.id,
            jobId: position.job_id,
            stepId,
            isLocked: setup.is_locked,
            canEdit: !isReadOnly,
          })}
        </>
      )}
      {approve.error && <ProblemNotice>{getErrorText(approve.error)}</ProblemNotice>}
      <StepFooter
        label={isReady ? 'Continue' : 'Mark as ready and continue'}
        onContinue={() => (isReady ? goOn() : approve.mutate(stepId, { onSuccess: goOn }))}
        isBusy={approve.isPending}
        hasSaveState={false}
      />
    </div>
  );
}
