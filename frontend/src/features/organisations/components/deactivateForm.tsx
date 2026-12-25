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

import { useDeactivateOrganisation } from '../api/hooks/useDeactivateOrganisation';
import { deactivateSchema, type DeactivateInput } from '../schema';

export function DeactivateForm({ organisationId, onDone }: { organisationId: string; onDone: () => void }) {
  const deactivate = useDeactivateOrganisation();
  const form = useForm<DeactivateInput>({
    resolver: zodResolver(deactivateSchema),
    mode: 'all',
    defaultValues: { reason: '' },
  });

  const onSubmit = async (values: DeactivateInput) => {
    try {
      await deactivate.mutateAsync({ id: organisationId, reason: values.reason });
      onDone();
    } catch (error) {
      applyServerErrors(error, ['reason'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <TextAreaField<DeactivateInput>
              name="reason"
              label="Reason"
              isOptional
              maxLength={1000}
              description="Saved in the status history."
            />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton variant="destructive" pendingLabel="Deactivating…">
                Deactivate
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
