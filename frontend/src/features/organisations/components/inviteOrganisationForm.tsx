'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { OrganisationAndAdminFields } from '@/components/form/organisationAndAdminFields';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { EMPTY_ORGANISATION_AND_ADMIN, organisationAndAdminFields } from '@/lib/forms/organisationFields';

import { useInviteOrganisation } from '../api/hooks/useInviteOrganisation';
import { ALL_MODULE_CODES } from '../modules';
import { inviteOrganisationSchema, type InviteOrganisationInput } from '../schema';
import type { OrganisationInvite } from '../types';

export function InviteOrganisationForm({
  onInvited,
}: {
  onInvited: (invite: OrganisationInvite, email: string) => void;
}) {
  const inviteOrganisation = useInviteOrganisation();
  const form = useForm<InviteOrganisationInput>({
    resolver: zodResolver(inviteOrganisationSchema),
    mode: 'all',
    defaultValues: { ...EMPTY_ORGANISATION_AND_ADMIN, modules: ALL_MODULE_CODES },
  });

  const onSubmit = async (values: InviteOrganisationInput) => {
    try {
      onInvited(await inviteOrganisation.mutateAsync(values), values.admin.email);
    } catch (error) {
      // The API answers 409 without a field when the email is taken.
      if (error instanceof ApiError && error.status === 409) {
        form.setError('admin.email', { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(error, organisationAndAdminFields, form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <OrganisationAndAdminFields />
            <Note>
              They start on the Free plan and get its free credits when they set a password. After that they buy
              credits. You can give another plan later, from the organisation&apos;s page.
            </Note>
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
