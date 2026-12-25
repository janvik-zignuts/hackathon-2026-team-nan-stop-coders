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

type RegisterFormProps = {
  /** Called with the admin's email, once the invite link is on its way there. */
  onInviteSent: (email: string) => void;
};

export function RegisterForm({ onInviteSent }: RegisterFormProps) {
  const registerOrganisation = useRegisterOrganisation();
  const form = useForm<RegisterInput>({
    resolver: zodResolver(registerSchema),
    mode: 'all',
    defaultValues: EMPTY_ORGANISATION_AND_ADMIN,
  });

  const onSubmit = async (values: RegisterInput) => {
    try {
      const { email_sent } = await registerOrganisation.mutateAsync(values);
      if (email_sent) return onInviteSent(values.admin.email);
      // The form stays filled in: registering again replaces this registration and sends a new link.
      form.setError('root.server', {
        type: 'server',
        message: `We couldn't send the invite link to ${values.admin.email}. Check the address and register again.`,
      });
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
