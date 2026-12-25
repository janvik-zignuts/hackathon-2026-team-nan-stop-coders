'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { reasonSchema, type ReasonInput } from '../schema';
import { DialogForm } from './dialogForm';

type ReasonFormProps = {
  submitLabel: string;
  pendingLabel: string;
  onSubmit: (reason: string) => Promise<unknown>;
  onDone: () => void;
};

/** An action that needs only a reason. */
export function ReasonForm({ submitLabel, pendingLabel, onSubmit, onDone }: ReasonFormProps) {
  const form = useForm<ReasonInput>({
    resolver: zodResolver(reasonSchema),
    mode: 'all',
    defaultValues: { reason: '' },
  });

  const save = async ({ reason }: ReasonInput) => {
    try {
      await onSubmit(reason);
      onDone();
    } catch (error) {
      applyServerErrors(error, ['reason'], form.setError);
    }
  };

  return (
    <DialogForm form={form} onSubmit={save} submitLabel={submitLabel} pendingLabel={pendingLabel}>
      <TextAreaField<ReasonInput>
        name="reason"
        label="Your reason"
        description="Only your team sees it."
        maxLength={2000}
      />
    </DialogForm>
  );
}
