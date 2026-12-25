'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useDecide } from '../api/hooks/useDecide';
import { useDecisions } from '../api/hooks/useDecisions';
import { decisionLabels, refusalData } from '../display';
import { applyApiErrors } from '../formErrors';
import { decisionSchema, type DecisionFormInput } from '../schema';
import type { ApplicationDetail, DecisionOutcome } from '../types';

const ACTIONS: Record<DecisionOutcome, string> = {
  move_forward: 'Move forward',
  select: 'Select',
  hold: 'Put on hold',
  end_hold: 'End hold',
  reject: 'Reject',
};

function outcomesFor({ stage, on_hold: onHold, allowed }: ApplicationDetail): DecisionOutcome[] {
  if (!allowed.can_decide || stage === 'selected' || stage === 'rejected') return [];
  return [...(allowed.next_step ? (['move_forward'] as const) : []), 'select', onHold ? 'end_hold' : 'hold', 'reject'];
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
              {ACTIONS[item]}
            </Button>
          ))}
          {!outcomes.length && <p className="text-muted-foreground">There is nothing for you to decide here.</p>}
        </div>
      )}
      <History applicationId={application.id} />
    </Panel>
  );
}

type FormProps = { application: ApplicationDetail; outcome: DecisionOutcome; onDone: () => void };

function DecisionForm({ application, outcome, onDone }: FormProps) {
  const needsWindow = outcome === 'move_forward' && application.allowed.next_step?.kind === 'interview';
  const form = useForm<DecisionFormInput>({
    resolver: zodResolver(decisionSchema),
    mode: 'all',
    defaultValues: {
      needsReason: outcome !== 'end_hold',
      needsWindow,
      reason: '',
      startsAt: '',
      endsAt: '',
    },
  });
  const decide = useDecide(application.id);
  /** The server asks for a second yes while warnings are unchecked or the score is not complete. */
  const [warning, setWarning] = useState('');

  const submit = async ({ reason, startsAt, endsAt }: DecisionFormInput) => {
    try {
      await decide.mutateAsync({
        outcome,
        version: application.version,
        reason,
        ...(warning && { confirm: true }),
        ...(needsWindow && {
          window: {
            starts_at: new Date(startsAt).toISOString(),
            ends_at: new Date(endsAt).toISOString(),
            time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
          },
        }),
      });
      notify.success(`${decisionLabels[outcome]}.`);
      onDone();
    } catch (error) {
      if (refusalData<{ needs_confirmation: boolean }>(error).needs_confirmation) {
        setWarning(error instanceof Error ? error.message : 'Some things are not checked yet.');
        return;
      }
      applyApiErrors(
        error,
        { reason: 'reason', 'window.starts_at': 'startsAt', 'window.ends_at': 'endsAt' },
        form.setError,
      );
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
            {needsWindow && (
              <>
                <p>When can they join the interview? Times are in your time zone.</p>
                <TextField<DecisionFormInput> name="startsAt" type="datetime-local" label="Opens" required />
                <TextField<DecisionFormInput> name="endsAt" type="datetime-local" label="Closes" required />
              </>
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
                {warning ? 'Decide anyway' : ACTIONS[outcome]}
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
      <h3>History</h3>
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
