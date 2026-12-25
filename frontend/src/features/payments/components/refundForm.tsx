'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { TriangleAlertIcon } from 'lucide-react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { formatMoney } from '@/lib/platform/money';

import { useRefundPayment } from '../api/hooks/useRefundPayment';
import { refundSchema, toRefundBody, type RefundInput } from '../schema';
import type { Payment } from '../types';

export function RefundForm({ payment, onRefunded }: { payment: Payment; onRefunded: () => void }) {
  const refund = useRefundPayment();
  const form = useForm<RefundInput>({
    resolver: zodResolver(refundSchema(payment)),
    mode: 'all',
    defaultValues: { amount: '', reference: '', reason: '' },
  });
  const isRazorpay = payment.method === 'razorpay';
  const total = formatMoney(payment.amount_minor, payment.currency);

  const onSubmit = async (values: RefundInput) => {
    try {
      await refund.mutateAsync([payment.id, toRefundBody(values)]);
      onRefunded();
    } catch (error) {
      const amountError = error instanceof ApiError ? error.fieldErrors.amount_minor : undefined;
      if (amountError) form.setError('amount', { type: 'server', message: amountError }, { shouldFocus: true });
      else applyServerErrors(error, ['reference', 'reason'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <Alert variant="destructive">
              <TriangleAlertIcon aria-hidden />
              <AlertDescription>
                {isRazorpay
                  ? 'Razorpay really pays this money back to the customer.'
                  : 'Pay the money back from your bank first. This only records it.'}{' '}
                The unused credits of the order are removed and a credit note is created. This cannot be undone.
              </AlertDescription>
            </Alert>
            <TextField<RefundInput>
              name="amount"
              label="Amount (₹)"
              inputMode="decimal"
              autoComplete="off"
              description={`Leave empty to refund the full ${total}.`}
            />
            {!isRazorpay && (
              <TextField<RefundInput>
                name="reference"
                label="Transfer number of the refund"
                autoComplete="off"
                maxLength={100}
                required
              />
            )}
            <TextAreaField<RefundInput> name="reason" label="Reason" required />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton variant="destructive" pendingLabel="Refunding…">
                {isRazorpay ? 'Pay money back' : 'Record refund'}
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
