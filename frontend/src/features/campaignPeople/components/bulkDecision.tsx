'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { CircleAlertIcon, CircleCheckIcon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { LineList } from '@/components/lineList';
import { Modal, ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { Button } from '@/components/ui/button';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';
import { isCall } from '@/lib/roundKind';

import { useDecideForPeople } from '../api/hooks/useDecideForPeople';
import { countPeople, likelyNextStep } from '../display';
import { bulkDecisionSchema, type BulkDecisionForm } from '../schema';
import type { BulkAction, BulkDecisionInput, BulkItemResult, CampaignPerson } from '../types';

const TEXT: Record<
  BulkAction,
  { title: (who: string) => string; description: string; submit: string; pending: string; done: string }
> = {
  move_forward: {
    title: (who) => `Move ${who} to the next step`,
    description: 'Each person gets an email with their personal link. Everyone must be waiting for the same step.',
    submit: 'Move to the next step',
    pending: 'Moving…',
    done: 'moved to the next step',
  },
  hold: {
    title: (who) => `Put ${who} on hold`,
    description: 'They cannot start a new step until you end the hold on their report. They are not told.',
    submit: 'Put on hold',
    pending: 'Saving…',
    done: 'put on hold',
  },
  reject: {
    title: (who) => `Reject ${who}`,
    description: 'This cannot be undone. Each person gets an email that says they were not selected.',
    submit: 'Reject',
    pending: 'Rejecting…',
    done: 'rejected',
  },
};

type BulkDecisionProps = {
  campaignId: string;
  /** `null` while closed. */
  request: { action: BulkAction; people: CampaignPerson[] } | null;
  onClose: () => void;
  /** The people whose decision is saved. */
  onHandled: (people: CampaignPerson[]) => void;
};

export function BulkDecision({ campaignId, request, onClose, onHandled }: BulkDecisionProps) {
  return (
    <Modal
      open={!!request}
      onOpenChange={(open) => !open && onClose()}
      title={request ? TEXT[request.action].title(countPeople(request.people.length)) : ''}
      description={request ? TEXT[request.action].description : undefined}
      size="lg"
    >
      {request && <DecisionSteps campaignId={campaignId} {...request} onHandled={onHandled} />}
    </Modal>
  );
}

type Decided = { input: BulkDecisionInput; items: BulkItemResult[] };

/** The reason first, then the result of each person. */
function DecisionSteps({
  campaignId,
  action,
  people,
  onHandled,
}: Pick<BulkDecisionProps, 'campaignId' | 'onHandled'> & { action: BulkAction; people: CampaignPerson[] }) {
  const decide = useDecideForPeople(campaignId);
  const [decided, setDecided] = useState<Decided | null>(null);

  const send = async (input: BulkDecisionInput) => {
    const { items } = await decide.mutateAsync(input);
    const handled = new Set(items.filter(({ ok }) => ok).map(({ application_id }) => application_id));
    onHandled(people.filter(({ id }) => handled.has(id)));
    return items;
  };

  if (!decided) {
    return (
      <DecisionForm
        action={action}
        people={people}
        onSend={async (input) => setDecided({ input, items: await send(input) })}
      />
    );
  }

  const toConfirm = decided.items.filter(({ ok, needs_confirmation }) => !ok && needs_confirmation);
  const confirmAnyway = async () => {
    const input = { ...decided.input, ids: toConfirm.map(({ application_id }) => application_id), confirm: true };
    try {
      const again = new Map((await send(input)).map((item) => [item.application_id, item]));
      setDecided({ ...decided, items: decided.items.map((item) => again.get(item.application_id) ?? item) });
    } catch (error) {
      notify.danger(error instanceof Error ? error.message : 'Something went wrong. Please try again.');
    }
  };

  return (
    <DecisionResults
      action={action}
      people={people}
      items={decided.items}
      confirmCount={toConfirm.length}
      isConfirming={decide.isPending}
      onConfirm={() => void confirmAnyway()}
    />
  );
}

function DecisionForm({
  action,
  people,
  onSend,
}: {
  action: BulkAction;
  people: CampaignPerson[];
  onSend: (input: BulkDecisionInput) => Promise<void>;
}) {
  // The server has the last word: it asks for a time when this guess is wrong.
  const [needsTime, setNeedsTime] = useState(
    action === 'move_forward' && people.some((person) => isCall(likelyNextStep(person))),
  );
  const form = useForm<BulkDecisionForm>({
    resolver: zodResolver(bulkDecisionSchema(needsTime)),
    mode: 'all',
    defaultValues: { reason: '', starts_at: '', ends_at: '' },
  });
  const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const text = TEXT[action];

  const onSubmit = async ({ reason, starts_at, ends_at }: BulkDecisionForm) => {
    try {
      await onSend({
        ids: people.map(({ id }) => id),
        action,
        reason,
        ...(needsTime && {
          window: {
            starts_at: new Date(starts_at).toISOString(),
            ends_at: new Date(ends_at).toISOString(),
            time_zone: timeZone,
          },
        }),
      });
    } catch (error) {
      const problems = error instanceof ApiError ? error.fieldErrors : {};
      const start = problems['window.starts_at'] ?? problems.window;
      const end = problems['window.ends_at'];
      if (start) {
        setNeedsTime(true);
        form.setError('starts_at', { type: 'server', message: start });
      }
      if (end) form.setError('ends_at', { type: 'server', message: end });
      if (!start && !end) applyServerErrors(error, ['reason'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <p className="max-h-24 overflow-y-auto wrap-break-word">
              <span className="text-muted-foreground">For </span>
              <strong>{people.map(({ name }) => name).join(', ')}</strong>
            </p>
            <TextAreaField<BulkDecisionForm>
              name="reason"
              label="Reason"
              description="Saved for each person, only for your team. It is never sent to them."
              rows={3}
              maxLength={2000}
              required
            />
            {needsTime && (
              <fieldset className="flex min-w-0 animate-in flex-col gap-3 duration-200 fade-in motion-reduce:animate-none">
                <legend className="mb-2 font-bold">When can they join the call?</legend>
                <div className="grid gap-4 sm:grid-cols-2">
                  <TextField<BulkDecisionForm> name="starts_at" label="From" type="datetime-local" required />
                  <TextField<BulkDecisionForm> name="ends_at" label="Until" type="datetime-local" required />
                </div>
                <p className="text-sm text-muted-foreground">
                  Times are in your timezone, {timeZone.replaceAll('_', ' ')}. At most 60 days apart.
                </p>
              </fieldset>
            )}
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton variant={action === 'reject' ? 'destructive' : 'default'} pendingLabel={text.pending}>
                {text.submit}
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

function DecisionResults({
  action,
  people,
  items,
  confirmCount,
  isConfirming,
  onConfirm,
}: {
  action: BulkAction;
  people: CampaignPerson[];
  items: BulkItemResult[];
  confirmCount: number;
  isConfirming: boolean;
  onConfirm: () => void;
}) {
  const names = new Map(people.map(({ id, name }) => [id, name]));
  const done = items.filter(({ ok }) => ok).length;
  // The ones that need attention come first.
  const sorted = [...items].sort((a, b) => Number(a.ok) - Number(b.ok));

  return (
    <div className="flex flex-col gap-4">
      <p role="status" className="font-bold">
        {countPeople(done)} {TEXT[action].done}.
        {done < items.length && ` ${countPeople(items.length - done)} not changed.`}
      </p>
      <LineList aria-label="Result for each person">
        {sorted.map(({ application_id, ok, message }) => (
          <li key={application_id} className="flex items-start gap-3">
            {ok ? (
              <CircleCheckIcon aria-hidden className="mt-0.5 size-5 shrink-0 text-success-foreground" />
            ) : (
              <CircleAlertIcon aria-hidden className="mt-0.5 size-5 shrink-0 text-warning-foreground" />
            )}
            <div className="min-w-0">
              <strong className="wrap-break-word">{names.get(application_id) ?? 'Unknown person'}</strong>
              <p>{message}</p>
            </div>
          </li>
        ))}
      </LineList>
      {confirmCount > 0 && (
        <Note>
          You can still reject {countPeople(confirmCount)} now, without checking the warnings or waiting for the full
          score. This cannot be undone.
        </Note>
      )}
      <ModalFooter isBusy={isConfirming}>
        <ModalCancel>Close</ModalCancel>
        {confirmCount > 0 && (
          <Button
            type="button"
            variant="destructive"
            disabled={isConfirming}
            aria-busy={isConfirming}
            onClick={onConfirm}
          >
            {isConfirming ? 'Rejecting…' : `Reject ${countPeople(confirmCount)} anyway`}
          </Button>
        )}
      </ModalFooter>
    </div>
  );
}
