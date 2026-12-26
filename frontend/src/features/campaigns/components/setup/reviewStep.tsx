'use client';

import { Panel } from '@/components/panel';
import { notify } from '@/lib/notify';

import { useFinalisePosition } from '../../api/hooks/useChangeRounds';
import { count, getErrorText, getStepLabel, getTitle, joinWords } from '../../display';
import { readMissing } from '../../missing';
import type { PositionRounds } from '../../types';
import { WithRounds, type PositionStepParts } from './positionParts';
import { Hints } from './roundsStep';
import { useSetupNavigation } from './setupContext';
import { MissingList, ProblemNotice, StepFooter, StepIntro } from './setupParts';

/** The last look at one opening. After this it is read only, and campaigns can use it. */
export function ReviewStep(parts: PositionStepParts) {
  return <WithRounds {...parts}>{(plan) => <Review {...parts} plan={plan} />}</WithRounds>;
}

function Review({ campaign, position, setup, plan }: PositionStepParts & { plan: PositionRounds }) {
  const { goNext } = useSetupNavigation();
  const finalise = useFinalisePosition(campaign.id);
  const { missing, publish_problems: blockers, rounds, finalised_at } = plan;
  const isComplete = !missing.length;
  const canFinalise = isComplete && !finalised_at;

  const finish = () =>
    finalise.mutate(position.job_id, {
      onSuccess: () => {
        notify.success('The opening is ready. Campaigns can use it now.');
        goNext();
      },
    });

  return (
    <>
      <StepIntro title="Final review">
        {canFinalise
          ? 'Every part is ready. Look once more, then finalise the opening so that campaigns can use it.'
          : 'The whole opening at a glance.'}
      </StepIntro>
      {!isComplete && (
        <Panel as="div" tone="sun">
          <h3>{count(missing.length, 'thing')} left to do</h3>
          <MissingList items={missing.map((item) => readMissing(item, campaign.jobs))} />
        </Panel>
      )}
      {blockers.length > 0 && (
        <div className="flex flex-col gap-2">
          <p className="font-bold">Campaigns cannot use it yet, because:</p>
          <Hints items={blockers} />
        </div>
      )}
      <Panel as="div">
        <h3 className="wrap-anywhere">{getTitle(position)}</h3>
        <p>
          <strong>Skills:</strong> {joinWords(setup.skills.map(({ name }) => name)) || 'none yet'}
        </p>
        <ol className="flex flex-col gap-2 empty:hidden">
          {rounds.map(({ id, name, kind, interview_setup, minutes, weight }, index) => (
            <li key={id}>
              <strong className="wrap-anywhere">
                {index + 1}. {name}
              </strong>
              <p className="text-muted-foreground">
                {getStepLabel({ kind, interview_setup })} · {minutes} min · {weight}% of the score
              </p>
            </li>
          ))}
        </ol>
      </Panel>
      {finalise.error && <ProblemNotice>{getErrorText(finalise.error)}</ProblemNotice>}
      <StepFooter
        label={canFinalise ? 'Finalise opening' : finalised_at ? 'Back to openings' : 'Finish later'}
        onContinue={() => (canFinalise ? finish() : goNext())}
        isBusy={finalise.isPending}
        hasSaveState={false}
      />
    </>
  );
}
