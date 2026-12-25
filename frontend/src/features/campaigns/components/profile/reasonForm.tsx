'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Button } from '@/components/ui/button';

import { applyApiErrors } from '../../formErrors';
import { reasonSchema, type ReasonInput } from '../../schema';

type ReasonFormProps = {
  submitLabel: string;
  /** Throws when it was refused. The message shows on the form. */
  onSubmit: (reason: string) => Promise<unknown>;
  onDone: () => void;
};

/** One reason and a button, for actions that the history has to explain later. */
export function ReasonForm({ submitLabel, onSubmit, onDone }: ReasonFormProps) {
  const form = useForm<ReasonInput>({
    resolver: zodResolver(reasonSchema),
    mode: 'all',
    defaultValues: { reason: '' },
  });

  const submit = async ({ reason }: ReasonInput) => {
    try {
      await onSubmit(reason);
      onDone();
    } catch (error) {
      applyApiErrors(error, { reason: 'reason' }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <TextAreaField<ReasonInput>
              name="reason"
              label="Reason"
              description="For your team only. The candidate never sees it."
              rows={2}
              required
            />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…" className="max-sm:w-full">
                {submitLabel}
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
