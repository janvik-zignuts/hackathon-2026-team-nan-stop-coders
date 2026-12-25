'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useCancelOrder } from '../api/hooks/useCancelOrder';
import { cancelOrderSchema, type CancelOrderInput } from '../schema';

export function CancelOrderForm({ orderId, onCancelled }: { orderId: string; onCancelled: () => void }) {
  const cancelOrder = useCancelOrder();
  const form = useForm<CancelOrderInput>({
    resolver: zodResolver(cancelOrderSchema),
    mode: 'all',
    defaultValues: { reason: '' },
  });

  const onSubmit = async (values: CancelOrderInput) => {
    try {
      await cancelOrder.mutateAsync([orderId, values]);
      onCancelled();
    } catch (error) {
      applyServerErrors(error, ['reason'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <TextAreaField<CancelOrderInput> name="reason" label="Reason" isOptional />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel>Keep order</ModalCancel>
              <SubmitButton variant="destructive" pendingLabel="Cancelling…">
                Cancel order
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
