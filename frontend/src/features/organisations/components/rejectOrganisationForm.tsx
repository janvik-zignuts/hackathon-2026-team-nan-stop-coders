'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useId } from 'react';
import { Controller, FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Field, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field';
import { Textarea } from '@/components/ui/textarea';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useRejectOrganisation } from '../api/hooks/useRejectOrganisation';
import { rejectOrganisationFields, rejectOrganisationSchema, type RejectOrganisationInput } from '../schema';

export function RejectOrganisationForm({ id, onRejected }: { id: string; onRejected: () => void }) {
  const rejectOrganisation = useRejectOrganisation();
  const fieldId = useId();
  const form = useForm<RejectOrganisationInput>({
    resolver: zodResolver(rejectOrganisationSchema),
    mode: 'all',
    defaultValues: { reason: '' },
  });

  const onSubmit = async (values: RejectOrganisationInput) => {
    try {
      await rejectOrganisation.mutateAsync({ id, ...values });
      onRejected();
    } catch (submitError) {
      applyServerErrors(submitError, rejectOrganisationFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <Controller
              control={form.control}
              name="reason"
              render={({ field, fieldState: { error } }) => (
                <Field data-invalid={!!error}>
                  <FieldLabel htmlFor={fieldId} required>
                    Reason
                  </FieldLabel>
                  <Textarea
                    {...field}
                    id={fieldId}
                    required
                    aria-invalid={!!error}
                    aria-describedby={error ? `${fieldId}-error` : undefined}
                  />
                  <FieldError id={`${fieldId}-error`} errors={[error]} />
                </Field>
              )}
            />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton variant="destructive" pendingLabel="Rejecting…">
                Reject request
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
