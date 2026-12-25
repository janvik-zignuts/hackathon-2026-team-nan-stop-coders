'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useAdjustCredits } from '../api/hooks/useAdjustCredits';
import { creditAdjustmentSchema, type CreditAdjustmentInput } from '../schema';

export function CreditAdjustmentForm({ organisationId, onDone }: { organisationId: string; onDone: () => void }) {
  const adjust = useAdjustCredits();
  const form = useForm<CreditAdjustmentInput>({
    resolver: zodResolver(creditAdjustmentSchema),
    mode: 'all',
    defaultValues: { amount: '', reason: '' },
  });

  const onSubmit = async (values: CreditAdjustmentInput) => {
    try {
      await adjust.mutateAsync({ id: organisationId, amount: Number(values.amount), reason: values.reason });
      onDone();
    } catch (error) {
      applyServerErrors(error, ['amount', 'reason'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <TextField<CreditAdjustmentInput>
              name="amount"
              label="Credits"
              autoComplete="off"
              required
              description="5 adds five credits, -5 takes five away."
            />
            <TextAreaField<CreditAdjustmentInput>
              name="reason"
              label="Reason"
              maxLength={1000}
              description="Kept in the credit history."
            />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">Adjust credits</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
