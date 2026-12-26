'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Panel } from '@/components/panel';
import { ProctoringOption } from '@/components/proctoringOption';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { useProctoringOptions } from '@/lib/hooks/useProctoringOptions';
import { notify } from '@/lib/notify';
import { isCall, stepWords, type StepKind } from '@/lib/roundKind';

import { useDecide } from '../api/hooks/useDecide';
import { useDecisions } from '../api/hooks/useDecisions';
import {
  canUseCamera,
  decisionLabels,
  PROCTORING_NOT_SAVED,
  refusalData,
  toTimeWindow,
  WINDOW_ERRORS,
} from '../display';
import { applyApiErrors } from '../formErrors';
import { decisionSchema, type DecisionFormInput } from '../schema';
import type { ApplicationDetail, DecisionOutcome, MessageTemplate } from '../types';
import { MessageField } from './messageField';
import { WindowFields } from './windowFields';

const DECISION_ACTIONS: Record<DecisionOutcome, string> = {
  move_forward: 'Move forward',
  select: 'Select',
  hold: 'Put on hold',
  end_hold: 'End hold',
  reject: 'Reject',
};

/** The button of a decision. Moving forward names the round it opens. */
export function decisionAction(outcome: DecisionOutcome, { stage, allowed }: ApplicationDetail) {
  const next = allowed.next_step;
  if (outcome !== 'move_forward' || !next) return DECISION_ACTIONS[outcome];
  return `Move to ${next.kind === stage ? 'next ' : ''}${stepWords[next.kind]}`;
}

export function outcomesFor({ stage, on_hold: onHold, allowed }: ApplicationDetail): DecisionOutcome[] {
  if (!allowed.can_decide || stage === 'selected' || stage === 'rejected') return [];
  return [
    ...(allowed.next_step ? (['move_forward'] as const) : []),
    // The server refuses to select someone who has not been in a round
    ...(stage !== 'applied' ? (['select'] as const) : []),
    onHold ? 'end_hold' : 'hold',
    'reject',
  ];
}

export function DecisionPanel({ application }: { application: ApplicationDetail }) {
  const [outcome, setOutcome] = useState<DecisionOutcome | null>(null);
  const outcomes = outcomesFor(application);

  return (
    <Panel aria-labelledby="decision-title">
      <h2 id="decision-title">Decision</h2>
      <p>{application.next_action.text}</p>
      {outcome ? (
        <DecisionForm key={outcome} application={application} outcome={outcome} onDone={() => setOutcome(null)} />
      ) : (
        <div className="flex flex-wrap gap-3">
          {outcomes.map((item) => (
            <Button
              key={item}
              type="button"
              variant={item === 'move_forward' || item === 'select' ? 'default' : 'outline'}
              className="max-sm:w-full"
              onClick={() => setOutcome(item)}
            >
              {decisionAction(item, application)}
            </Button>
          ))}
          {!outcomes.length && <p className="text-muted-foreground">There is nothing for you to decide here.</p>}
        </div>
      )}
      <History applicationId={application.id} />
    </Panel>
  );
}

const OPEN_EMAILS: Record<StepKind, MessageTemplate> = {
  test: 'test_open',
  interview: 'interview_invite',
  work_task: 'work_task_open',
  group_discussion: 'discussion_next',
};

/** The email each decision sends. Holding sends none. */
function templateFor(outcome: DecisionOutcome, application: ApplicationDetail): MessageTemplate | null {
  if (outcome === 'select') return 'selected';
  if (outcome === 'reject') return 'not_selected';
  const next = application.allowed.next_step;
  return outcome === 'move_forward' && next ? OPEN_EMAILS[next.kind] : null;
}

type FormProps = { application: ApplicationDetail; outcome: DecisionOutcome; onDone: () => void };

export function DecisionForm({ application, outcome, onDone }: FormProps) {
  const needsWindow = outcome === 'move_forward' && isCall(application.allowed.next_step?.kind);
  const proctoring = useProctoringOptions();
  const canProctor = proctoring.data?.can_proctor;
  const hasProctoring = needsWindow && canUseCamera(application);
  const form = useForm<DecisionFormInput>({
    resolver: zodResolver(decisionSchema),
    mode: 'all',
    defaultValues: {
      needsReason: outcome !== 'end_hold',
      needsWindow,
      reason: '',
      startsAt: '',
      endsAt: '',
      message: '',
      isProctored: false,
    },
  });
  const decide = useDecide(application.id);
  const template = templateFor(outcome, application);
  /** The server asks for a second yes while warnings are unchecked or the score is not complete. */
  const [warning, setWarning] = useState('');

  const submit = async ({ reason, startsAt, endsAt, message, isProctored }: DecisionFormInput) => {
    try {
      const { isProctoringSaved } = await decide.mutateAsync({
        outcome,
        version: application.version,
        reason,
        ...(warning && { confirm: true }),
        ...(needsWindow && { window: toTimeWindow({ startsAt, endsAt }) }),
        ...(message && { message }),
        ...(hasProctoring && canProctor && { isProctored }),
      });
      notify.success(`${decisionLabels[outcome]}.`);
      if (!isProctoringSaved) notify.warning(PROCTORING_NOT_SAVED);
      onDone();
    } catch (error) {
      if (refusalData<{ needs_confirmation: boolean }>(error).needs_confirmation) {
        setWarning(error instanceof Error ? error.message : 'Some things are not checked yet.');
        return;
      }
      applyApiErrors(error, { reason: 'reason', message: 'message', ...WINDOW_ERRORS }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            {outcome !== 'end_hold' && (
              <TextAreaField<DecisionFormInput>
                name="reason"
                label="Reason"
                required
                description="For your team only. The candidate never sees it."
                rows={3}
              />
            )}
            {needsWindow && <WindowFields<DecisionFormInput> />}
            {hasProctoring && (
              <ProctoringOption
                {...form.register('isProctored')}
                canProctor={canProctor}
                hasError={!!proctoring.error}
              />
            )}
            {template && (
              <MessageField<DecisionFormInput>
                applicationId={application.id}
                template={template}
                hasWindow={needsWindow}
              />
            )}
            <FormError />
            {warning && (
              <p role="alert" className="rounded-lg bg-sun-soft p-3">
                {warning} Press the button again if you understand and want to decide now.
              </p>
            )}
            <div className="flex flex-wrap gap-3">
              <SubmitButton
                pendingLabel="Saving…"
                variant={outcome === 'reject' ? 'destructive' : 'default'}
                className="max-sm:w-full"
              >
                {warning ? 'Decide anyway' : decisionAction(outcome, application)}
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

function History({ applicationId }: { applicationId: string }) {
  const decisions = useDecisions(applicationId);
  return (
    <div className="flex flex-col gap-2 border-t pt-4">
      <h3>Decisions so far</h3>
      <AsyncContent data={decisions.data} error={decisions.error} onRetry={() => void decisions.refetch()}>
        {({ items }) =>
          items.length ? (
            <ul className="flex flex-col gap-3">
              {items.map((item) => (
                <li key={item.id} className="wrap-break-word">
                  <strong>{decisionLabels[item.outcome]}</strong>
                  <span className="block text-sm text-muted-foreground">
                    {[item.decided_by, formatDay(item.created_at)].filter(Boolean).join(', ')}
                  </span>
                  {item.reason}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">No decisions yet.</p>
          )
        }
      </AsyncContent>
    </div>
  );
}
