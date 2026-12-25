'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { formatMoney, toMinor } from '@/lib/platform/money';

import { useRefundPayment } from '../api/hooks/useRefundPayment';
import { refundSchema, type RefundInput } from '../schema';
import type { Payment } from '../types';

export function RefundForm({ payment, onRefunded }: { payment: Payment; onRefunded: () => void }) {
  const refundPayment = useRefundPayment();
  const isOnline = payment.method === 'razorpay';
  const full = formatMoney(payment.amount_minor, payment.currency);
  const form = useForm<RefundInput>({
    resolver: zodResolver(refundSchema(payment)),
    mode: 'all',
    defaultValues: { amount: '', reference: '', reason: '' },
  });

  const onSubmit = async ({ amount, reference, reason }: RefundInput) => {
    try {
      await refundPayment.mutateAsync([
        payment.id,
        {
          reason,
          ...(amount && { amount_minor: toMinor(amount) }),
          ...(!isOnline && { reference }),
        },
      ]);
      onRefunded();
    } catch (error) {
      // `amount` goes to the API as `amount_minor`, so its error shows on the form.
      applyServerErrors(error, ['reference', 'reason'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <Note>
              {isOnline
                ? 'This was paid online. Razorpay sends the money back as soon as you confirm, and it cannot be undone.'
                : 'This only records a refund. Send the money back first, then enter its transfer number here.'}
            </Note>
            <TextField<RefundInput>
              name="amount"
              label="Amount to refund in rupees (optional)"
              description={`Leave it empty to refund all of it, ${full}.`}
              inputMode="decimal"
              autoComplete="off"
            />
            {!isOnline && (
              <TextField<RefundInput>
                name="reference"
                label="Transfer number of the refund"
                autoComplete="off"
                required
              />
            )}
            <TextAreaField<RefundInput> name="reason" label="Reason" required />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel>Keep payment</ModalCancel>
              <SubmitButton variant="destructive" pendingLabel="Refunding…">
                {isOnline ? 'Refund now' : 'Record refund'}
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
