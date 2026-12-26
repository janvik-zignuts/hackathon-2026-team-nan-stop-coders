'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { ConfirmDialog } from '@/components/confirmDialog';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { labelOf } from '@/lib/labelOf';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';
import { stepLabels } from '@/lib/roundKind';

import { useAttemptAction } from '../../api/hooks/useAttemptAction';
import { useLeaveOut } from '../../api/hooks/useLeaveOut';
import { useOfferSecondTry } from '../../api/hooks/useOfferSecondTry';
import { usePutBack } from '../../api/hooks/usePutBack';
import { errorText, scoreText, toTimeWindow, WINDOW_ERRORS } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { secondTrySchema, type SecondTryInput } from '../../schema';
import type { ApplicationDetail, AttemptInfo, StepResult } from '../../types';
import { WindowFields } from '../windowFields';
import { ReasonForm } from './reasonForm';

const ENDED_BY = { candidate: 'by the candidate', time: 'because the time ended', team: 'by your team' };

export function StepsPanel({ application }: { application: ApplicationDetail }) {
  const { score, marks_hidden: isHidden } = application;
  return (
    <Panel aria-labelledby="steps-title">
      <h2 id="steps-title">Steps and score</h2>
      <p className="text-lg font-bold">
        {score?.status === 'incomplete' ? 'Score not complete yet' : scoreText(score?.total, isHidden)}
      </p>
      <ul className="flex flex-col gap-3">
        {application.steps.map((step) => (
          <Step key={step.step_id} application={application} step={step} />
        ))}
      </ul>
    </Panel>
  );
}

function Step({ application, step }: { application: ApplicationDetail; step: StepResult }) {
  const [open, setOpen] = useState<'leaveOut' | 'secondTry' | null>(null);
  const leaveOut = useLeaveOut(application.id);
  const putBack = usePutBack(application.id);
  const attempts = application.attempts.filter((attempt) => attempt.step_id === step.step_id);
  const offered = application.second_tries.find((item) => item.step_id === step.step_id);
  const isUndecided = application.stage !== 'selected' && application.stage !== 'rejected';
  const canUpdate = application.allowed.can_update && isUndecided;
  const isRunning = attempts.some((attempt) => attempt.state === 'open' || attempt.state === 'dropped');
  // Also after an interview that stopped: it ends the stopped one.
  const canTryAgain = !offered && !isRunning && attempts.length > 0;

  return (
    <li className="flex min-w-0 flex-col gap-3 rounded-lg border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span>
          <strong>{labelOf(stepLabels, step.kind)}</strong>, {step.minutes} min, {step.weight}% of the score
        </span>
        <strong>
          {step.left_out
            ? 'Left out'
            : !step.finished
              ? 'Not finished'
              : scoreText(step.score, application.marks_hidden)}
        </strong>
      </div>
      {step.below_pass_mark && <p>Below the pass mark of {step.pass_mark}. This moves nobody by itself.</p>}
      {step.answers_to_mark > 0 && <p>{plural(step.answers_to_mark, 'answer')} waiting for a mark by a person.</p>}
      {step.left_out && step.left_out_reason && (
        <p className="wrap-break-word">
          Left out{step.left_out_by && ` by ${step.left_out_by}`}: {step.left_out_reason}
        </p>
      )}
      {attempts.map((attempt) => (
        <Attempt key={attempt.id} attempt={attempt} canUpdate={canUpdate} />
      ))}
      {offered && (
        <p>
          A second try was offered on {formatDateTime(offered.offered_at)}
          {offered.offered_by && ` by ${offered.offered_by}`} and is not used yet.
        </p>
      )}

      {open === 'leaveOut' && (
        <ReasonForm
          submitLabel="Leave out"
          onSubmit={async (reason) => {
            await leaveOut.mutateAsync({ stepId: step.step_id, reason });
            notify.success('Left out. The other steps now make the whole score.');
          }}
          onDone={() => setOpen(null)}
        />
      )}
      {open === 'secondTry' && (
        <SecondTryForm applicationId={application.id} step={step} onDone={() => setOpen(null)} />
      )}
      {!open && canUpdate && (
        <div className="flex flex-wrap gap-3">
          {step.left_out ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={putBack.isPending}
              onClick={() => putBack.mutate(step.step_id, { onError: (error) => notify.danger(errorText(error)) })}
            >
              Count this step again
            </Button>
          ) : (
            <>
              {canTryAgain && (
                <Button type="button" variant="outline" size="sm" onClick={() => setOpen('secondTry')}>
                  Offer a second try
                </Button>
              )}
              {!isRunning && (
                <Button type="button" variant="ghost" size="sm" onClick={() => setOpen('leaveOut')}>
                  Leave this step out
                </Button>
              )}
            </>
          )}
        </div>
      )}
    </li>
  );
}

function Attempt({ attempt, canUpdate }: { attempt: AttemptInfo; canUpdate: boolean }) {
  const act = useAttemptAction();
  const [isEnding, setIsEnding] = useState(false);
  const isStopped = attempt.state === 'needs_team';
  const onError = (error: unknown) => notify.danger(errorText(error));

  return (
    <div className="flex flex-col gap-2 rounded-lg bg-muted p-3">
      <p>
        Try {attempt.number}, {attempt.mode === 'voice' ? 'by voice' : 'by text'}, started{' '}
        {formatDateTime(attempt.started_at)}.{' '}
        {attempt.submitted_at
          ? `Finished ${formatDateTime(attempt.submitted_at)}${attempt.submitted_by ? ` ${ENDED_BY[attempt.submitted_by]}` : ''}.`
          : isStopped
            ? 'The connection was lost for more than 10 minutes.'
            : attempt.state === 'dropped'
              ? 'Paused: the connection was lost.'
              : 'Running now.'}{' '}
        {attempt.counted && <Badge variant="plain">Used for the score</Badge>}
      </p>
      {isStopped && canUpdate && (
        <div className="flex flex-wrap gap-3">
          <Button
            type="button"
            size="sm"
            disabled={act.isPending}
            onClick={() =>
              act.mutate(
                { id: attempt.id, action: 'continue' },
                { onSuccess: () => notify.success('The candidate can continue now.'), onError },
              )
            }
          >
            Let them continue
          </Button>
          <Button type="button" variant="outline" size="sm" disabled={act.isPending} onClick={() => setIsEnding(true)}>
            End it here
          </Button>
        </div>
      )}
      <ConfirmDialog
        open={isEnding}
        onOpenChange={setIsEnding}
        title="End this interview here?"
        description="The answers given so far are scored. The candidate cannot continue it."
        confirmLabel="End it"
        isConfirming={act.isPending}
        onConfirm={() =>
          act.mutate({ id: attempt.id, action: 'end' }, { onError, onSettled: () => setIsEnding(false) })
        }
      />
    </div>
  );
}

function SecondTryForm({
  applicationId,
  step,
  onDone,
}: {
  applicationId: string;
  step: StepResult;
  onDone: () => void;
}) {
  const needsWindow = step.kind === 'interview';
  const offer = useOfferSecondTry(applicationId);
  const form = useForm<SecondTryInput>({
    resolver: zodResolver(secondTrySchema),
    mode: 'all',
    defaultValues: { needsWindow, startsAt: '', endsAt: '' },
  });

  const submit = async (values: SecondTryInput) => {
    try {
      await offer.mutateAsync({ stepId: step.step_id, ...(needsWindow && { window: toTimeWindow(values) }) });
      notify.success('Offered. The candidate gets an email.');
      onDone();
    } catch (error) {
      applyApiErrors(error, WINDOW_ERRORS, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <p>The first try stays in the report. The newest finished try counts for the score.</p>
            {needsWindow && <WindowFields<SecondTryInput> />}
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Offering…" className="max-sm:w-full">
                Offer a second try
              </SubmitButton>
              <Button type="button" variant="outline" className="max-sm:w-full" onClick={onDone}>
                Cancel
              </Button>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
