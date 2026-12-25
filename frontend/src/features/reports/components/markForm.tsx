'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useChangeMark } from '../api/hooks/useChangeMark';
import { markSchema, type MarkInput } from '../schema';
import type { Mark } from '../types';
import { DialogForm } from './dialogForm';

export function MarkForm({ applicationId, mark, onDone }: { applicationId: string; mark: Mark; onDone: () => void }) {
  const changeMark = useChangeMark(applicationId);
  const form = useForm<MarkInput>({
    resolver: zodResolver(markSchema),
    mode: 'all',
    defaultValues: { score: mark.score === null ? '' : String(mark.score), reason: '' },
  });

  const save = async ({ score, reason }: MarkInput) => {
    try {
      await changeMark.mutateAsync({ markId: mark.id, body: { score: Number(score), reason } });
      onDone();
    } catch (error) {
      applyServerErrors(error, ['score', 'reason'], form.setError);
    }
  };

  return (
    <DialogForm form={form} onSubmit={save} submitLabel="Save the mark" pendingLabel="Saving…">
      <TextField<MarkInput>
        name="score"
        label="Mark"
        description="From 0 to 100."
        type="number"
        inputMode="numeric"
        min={0}
        max={100}
        required
      />
      <TextAreaField<MarkInput>
        name="reason"
        label="Your reason"
        description="Only your team sees it."
        maxLength={2000}
      />
    </DialogForm>
  );
}
