'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { OrganisationAndAdminFields } from '@/components/form/organisationAndAdminFields';
import { SubmitButton } from '@/components/form/submitButton';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { EMPTY_ORGANISATION_AND_ADMIN, organisationAndAdminFields } from '@/lib/forms/organisationFields';

import { useRegisterOrganisation } from '../api/hooks/useRegisterOrganisation';
import { registerSchema, type RegisterInput } from '../schema';
import type { OrganisationRegistered } from '../types';

export function RegisterForm({ onSuccess }: { onSuccess: (result: OrganisationRegistered) => void }) {
  const registerOrganisation = useRegisterOrganisation();
  const form = useForm<RegisterInput>({
    resolver: zodResolver(registerSchema),
    mode: 'all',
    defaultValues: EMPTY_ORGANISATION_AND_ADMIN,
  });

  const onSubmit = async (values: RegisterInput) => {
    try {
      onSuccess(await registerOrganisation.mutateAsync(values));
    } catch (error) {
      // The API answers 409, without a field, when the admin's email is already taken.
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
          <FieldGroup className="gap-5">
            <OrganisationAndAdminFields isSelf />
            <FormError />
            <SubmitButton pendingLabel="Registering…">Register</SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
