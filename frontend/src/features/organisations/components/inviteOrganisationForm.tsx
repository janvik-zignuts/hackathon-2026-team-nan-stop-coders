'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup, FieldSeparator } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useInviteOrganisation } from '../api/hooks/useInviteOrganisation';
import { ALL_MODULE_CODES } from '../modules';
import { inviteOrganisationFields, inviteOrganisationSchema, type InviteOrganisationInput } from '../schema';
import type { OrganisationInvite } from '../types';
import { ModuleCheckboxes } from './moduleCheckboxes';

export function InviteOrganisationForm({ onInvited }: { onInvited: (invite: OrganisationInvite) => void }) {
  const inviteOrganisation = useInviteOrganisation();
  const form = useForm<InviteOrganisationInput>({
    resolver: zodResolver(inviteOrganisationSchema),
    mode: 'all',
    defaultValues: {
      organisation_name: '',
      owner_email: '',
      industry: '',
      website: '',
      phone: '',
      modules: ALL_MODULE_CODES,
    },
  });

  const onSubmit = async (values: InviteOrganisationInput) => {
    try {
      onInvited(await inviteOrganisation.mutateAsync(values));
    } catch (error) {
      applyServerErrors(error, inviteOrganisationFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <div className="grid items-start gap-4 sm:grid-cols-2">
              <TextField<InviteOrganisationInput> name="organisation_name" label="Organisation name" required />
              <TextField<InviteOrganisationInput>
                name="owner_email"
                type="email"
                label="Owner's email"
                autoComplete="off"
                required
              />
              <TextField<InviteOrganisationInput> name="industry" label="Industry" />
              <TextField<InviteOrganisationInput> name="phone" type="tel" label="Phone" autoComplete="off" />
              <div className="sm:col-span-2">
                <TextField<InviteOrganisationInput>
                  name="website"
                  type="url"
                  label="Website"
                  placeholder="example.com"
                />
              </div>
            </div>
            <FieldSeparator />
            <ModuleCheckboxes />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Sending invite…">Send invite</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
