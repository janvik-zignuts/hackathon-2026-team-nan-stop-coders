'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useRemoveOrganisation } from '../api/hooks/useRemoveOrganisation';
import { deleteOrganisationSchema, type DeleteOrganisationInput } from '../schema';

export function DeleteOrganisationForm({
  organisation,
  onDone,
}: {
  organisation: { id: string; name: string };
  onDone: () => void;
}) {
  const remove = useRemoveOrganisation();
  const form = useForm<DeleteOrganisationInput>({
    resolver: zodResolver(deleteOrganisationSchema(organisation.name)),
    mode: 'all',
    defaultValues: { confirmation: '' },
  });

  const onSubmit = async () => {
    try {
      await remove.mutateAsync(organisation.id);
      onDone();
    } catch (error) {
      applyServerErrors(error, [], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <p className="wrap-break-word">
              Type <strong>{organisation.name}</strong> to confirm.
            </p>
            <TextField<DeleteOrganisationInput>
              name="confirmation"
              label="Organisation name"
              autoComplete="off"
              required
            />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton variant="destructive" pendingLabel="Deleting…">
                Delete organisation
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
