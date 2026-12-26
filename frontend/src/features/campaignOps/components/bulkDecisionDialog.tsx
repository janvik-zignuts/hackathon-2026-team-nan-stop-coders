'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Modal, ModalCancel, ModalFooter } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { plural } from '@/lib/plural';

import { useDecideMany } from '../api/hooks/useDecideMany';
import { errorText, toTimeWindow, WINDOW_ERRORS } from '../display';
import { applyApiErrors } from '../formErrors';
import { bulkSchema, type BulkFormInput } from '../schema';
import type { BulkAction, BulkInput, BulkResult } from '../types';
import { WindowFields } from './windowFields';

const LABELS: Record<BulkAction, string> = {
  move_forward: 'Move forward',
  hold: 'Put on hold',
  reject: 'Reject',
};
const people = (count: number) => plural(count, 'person', 'people');

type BulkDecisionDialogProps = {
  campaignId: string;
  action: BulkAction | null;
  /** Name by application ID. */
  chosen: ReadonlyMap<string, string>;
  onClose: () => void;
  /** The people whose decision was saved. */
  onDecided: (ids: string[]) => void;
};

/** One reason for several people. The server decides each on its own and says who was not changed. */
export function BulkDecisionDialog({ action, onClose, ...rest }: BulkDecisionDialogProps) {
  return (
    <Modal open={!!action} onOpenChange={(open) => !open && onClose()} title={action ? LABELS[action] : ''}>
      {action && <BulkDecision action={action} {...rest} />}
    </Modal>
  );
}

function BulkDecision({
  campaignId,
  action,
  chosen,
  onDecided,
}: Omit<BulkDecisionDialogProps, 'onClose'> & { action: BulkAction }) {
  const decide = useDecideMany(campaignId);
  // Kept from the start: the list behind drops the people who are decided.
  const [names] = useState(() => new Map(chosen));
  const [done, setDone] = useState<{ input: BulkInput; result: BulkResult } | null>(null);
  const form = useForm<BulkFormInput>({
    resolver: zodResolver(bulkSchema),
    mode: 'all',
    defaultValues: { action, hasWindow: false, reason: '', startsAt: '', endsAt: '' },
  });
  const hasWindow = useWatch({ control: form.control, name: 'hasWindow' });

  const send = async (input: BulkInput) => {
    const result = await decide.mutateAsync(input);
    onDecided(result.items.filter((item) => item.ok).map((item) => item.application_id));
    setDone({ input, result });
  };

  const submit = async (values: BulkFormInput) => {
    try {
      await send({
        ids: [...names.keys()],
        action,
        reason: values.reason,
        ...(action === 'move_forward' && values.hasWindow && { window: toTimeWindow(values) }),
      });
    } catch (error) {
      applyApiErrors(error, { reason: 'reason', ...WINDOW_ERRORS }, form.setError);
    }
  };

  if (done) {
    const { input, result } = done;
    const failed = result.items.filter((item) => !item.ok);
    const unsure = failed.filter((item) => item.needs_confirmation).map((item) => item.application_id);
    return (
      <div className="flex flex-col gap-4">
        <p role="status">
          <strong>{people(result.succeeded)} changed.</strong> {failed.length > 0 && `${people(failed.length)} not.`}
        </p>
        {failed.length > 0 && (
          <ul className="flex flex-col gap-2">
            {failed.map((item) => (
              <li key={item.application_id} className="rounded-lg border p-3 wrap-break-word">
                <strong>{names.get(item.application_id)}</strong>
                <span className="block">{item.message}</span>
              </li>
            ))}
          </ul>
        )}
        {decide.error && <p role="alert">{errorText(decide.error)}</p>}
        <ModalFooter isBusy={decide.isPending}>
          <ModalCancel>Close</ModalCancel>
          {unsure.length > 0 && (
            <Button
              type="button"
              variant="destructive"
              disabled={decide.isPending}
              // The error shows above.
              onClick={() => void send({ ...input, ids: unsure, confirm: true }).catch(() => {})}
            >
              I understand, decide for {people(unsure.length)}
            </Button>
          )}
        </ModalFooter>
      </div>
    );
  }

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4 pb-4">
            <p>
              For {people(names.size)}.{' '}
              {action === 'hold' ? 'They get no email.' : 'Each of them gets our standard email.'}
            </p>
            <TextAreaField<BulkFormInput>
              name="reason"
              label="Reason"
              description="Saved for each person. The candidates never see it."
              rows={3}
              required
            />
            {action === 'move_forward' && (
              <>
                <OptionCard
                  {...form.register('hasWindow')}
                  description="Needed for everyone whose next step is an AI interview or a group discussion."
                >
                  Set a time for the call
                </OptionCard>
                {hasWindow && <WindowFields<BulkFormInput> />}
              </>
            )}
            <FormError />
          </div>
        </FormFields>
        <ModalFooter isBusy={decide.isPending}>
          <ModalCancel />
          <SubmitButton pendingLabel="Saving…" variant={action === 'reject' ? 'destructive' : 'default'}>
            {LABELS[action]}
          </SubmitButton>
        </ModalFooter>
      </form>
    </FormProvider>
  );
}
