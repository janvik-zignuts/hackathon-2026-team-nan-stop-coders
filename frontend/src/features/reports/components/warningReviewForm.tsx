'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useForm, useWatch } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { OptionCard } from '@/components/optionCard';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useReviewWarning } from '../api/hooks/useReviewWarning';
import { REVIEW_DISPLAY } from '../labels';
import { warningReviewSchema, type WarningReviewInput } from '../schema';
import { WARNING_REVIEWS, type SessionWarning } from '../types';
import { DialogForm } from './dialogForm';

type WarningReviewFormProps = { applicationId: string; warning: SessionWarning; onDone: () => void };

export function WarningReviewForm({ applicationId, warning, onDone }: WarningReviewFormProps) {
  const reviewWarning = useReviewWarning(applicationId);
  const form = useForm<WarningReviewInput>({
    resolver: zodResolver(warningReviewSchema),
    mode: 'all',
    defaultValues: { review: warning.review ?? undefined, note: warning.review_note ?? '' },
  });
  const review = useWatch({ control: form.control, name: 'review' });

  const save = async (values: WarningReviewInput) => {
    try {
      await reviewWarning.mutateAsync({ warningId: warning.id, body: values });
      onDone();
    } catch (error) {
      applyServerErrors(error, ['review', 'note'], form.setError);
    }
  };

  return (
    <DialogForm form={form} onSubmit={save} submitLabel="Save" pendingLabel="Saving…">
      <fieldset className="flex flex-col gap-3">
        <legend className="sr-only">Your view</legend>
        {WARNING_REVIEWS.map((value) => (
          <OptionCard
            key={value}
            type="radio"
            value={value}
            {...form.register('review', { onChange: () => form.clearErrors('note') })}
          >
            {REVIEW_DISPLAY[value].label}
          </OptionCard>
        ))}
        <FieldError errors={[form.formState.errors.review]} />
      </fieldset>
      <TextAreaField<WarningReviewInput>
        name="note"
        label="Note"
        isOptional={review !== 'concern'}
        description="Only your team sees it."
        maxLength={2000}
      />
    </DialogForm>
  );
}
