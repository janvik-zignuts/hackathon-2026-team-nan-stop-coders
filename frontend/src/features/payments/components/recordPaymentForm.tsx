'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { PaymentFields } from '@/components/form/paymentFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { EMPTY_PAYMENT, paymentSchema, toPaymentBody, type PaymentInput } from '@/lib/forms/paymentFields';

import { useRecordPayment } from '../api/hooks/useRecordPayment';
import { orderPaymentSchema } from '../schema';
import type { AdminOrder, PaymentRecorded } from '../types';

export function RecordPaymentForm({
  order,
  onRecorded,
}: {
  order: AdminOrder;
  onRecorded: (result: PaymentRecorded) => void;
}) {
  const recordPayment = useRecordPayment();
  const form = useForm<PaymentInput>({
    resolver: zodResolver(orderPaymentSchema(order)),
    mode: 'all',
    defaultValues: EMPTY_PAYMENT,
  });

  const onSubmit = async (values: PaymentInput) => {
    try {
      onRecorded(await recordPayment.mutateAsync([order.id, toPaymentBody(values)]));
    } catch (error) {
      // `amount` goes to the API as `amount_minor`, so its error shows on the form.
      applyServerErrors(error, paymentSchema.keyof().options, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <PaymentFields />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Recording…">Record payment</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
