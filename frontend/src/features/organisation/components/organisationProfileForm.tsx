'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { organisationProfileFields, organisationProfileSchema, type OrganisationProfileInput } from '../schema';

type OrganisationProfileFormProps = {
  defaultValues: OrganisationProfileInput;
  /** False shows the values without a way to change them. */
  canEdit: boolean;
  onSubmit: (values: OrganisationProfileInput) => Promise<unknown>;
};

export function OrganisationProfileForm({ defaultValues, canEdit, onSubmit }: OrganisationProfileFormProps) {
  const form = useForm<OrganisationProfileInput>({
    resolver: zodResolver(organisationProfileSchema),
    defaultValues,
  });

  const submit = async (values: OrganisationProfileInput) => {
    try {
      await onSubmit(values);
    } catch (error) {
      applyServerErrors(error, organisationProfileFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <TextField<OrganisationProfileInput> name="name" label="Organisation name" readOnly={!canEdit} />
            <TextField<OrganisationProfileInput>
              name="contactEmail"
              type="email"
              label="Contact email"
              readOnly={!canEdit}
            />
            <FormError />
            {canEdit && (
              <SubmitButton pendingLabel="Saving…" className="self-start">
                Save changes
              </SubmitButton>
            )}
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
