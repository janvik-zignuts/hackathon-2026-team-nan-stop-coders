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

import { useUpdateOrganisation } from '../api/hooks/useUpdateOrganisation';
import { editOrganisationFields, editOrganisationSchema, type EditOrganisationInput } from '../schema';
import type { OrganisationProfile, OrganisationUpdate } from '../types';

/** `null` clears `website`, `phone` or `email` on the API; an empty field means that. */
const toUpdate = (values: EditOrganisationInput): OrganisationUpdate => ({
  name: values.name,
  industry: values.industry,
  website: values.website || null,
  phone: values.phone || null,
  email: values.email || null,
});

export function EditOrganisationForm({
  organisation,
  onUpdated,
}: {
  organisation: OrganisationProfile;
  onUpdated: () => void;
}) {
  const updateOrganisation = useUpdateOrganisation();
  const form = useForm<EditOrganisationInput>({
    resolver: zodResolver(editOrganisationSchema),
    mode: 'all',
    defaultValues: {
      name: organisation.name,
      industry: organisation.industry,
      website: organisation.website ?? '',
      phone: organisation.phone ?? '',
      email: organisation.email ?? '',
    },
  });

  const onSubmit = async (values: EditOrganisationInput) => {
    try {
      await updateOrganisation.mutateAsync([organisation.id, toUpdate(values)]);
      onUpdated();
    } catch (error) {
      applyServerErrors(error, editOrganisationFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <TextField<EditOrganisationInput> name="name" label="Organisation name" autoComplete="off" required />
            <TextField<EditOrganisationInput> name="industry" label="Industry (optional)" autoComplete="off" />
            <TextField<EditOrganisationInput>
              name="website"
              type="url"
              label="Website (optional)"
              placeholder="example.com"
              autoComplete="off"
            />
            <TextField<EditOrganisationInput>
              name="phone"
              type="tel"
              label="Phone (optional)"
              placeholder="+91 98765 43210"
              autoComplete="off"
            />
            <TextField<EditOrganisationInput>
              name="email"
              type="email"
              label="Contact email (optional)"
              placeholder="contact@company.com"
              autoComplete="off"
            />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">Save changes</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
