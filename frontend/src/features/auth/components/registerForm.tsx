'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { PasswordField } from '@/components/form/passwordField';
import { PasswordLengthHint } from '@/components/form/passwordLengthHint';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useRegisterOrganisation } from '../api/hooks/useRegisterOrganisation';
import { NEW_PASSWORD_MIN_LENGTH, registerFields, registerSchema, type RegisterInput } from '../schema';

type RegisterFormProps = { onSuccess: (values: RegisterInput) => void };

export function RegisterForm({ onSuccess }: RegisterFormProps) {
  const registerOrganisation = useRegisterOrganisation();
  const form = useForm<RegisterInput>({
    resolver: zodResolver(registerSchema),
    mode: 'all',
    defaultValues: { organisation_name: '', name: '', email: '', password: '', industry: '', website: '', phone: '' },
  });

  const onSubmit = async (values: RegisterInput) => {
    try {
      await registerOrganisation.mutateAsync(values);
      onSuccess(values);
    } catch (error) {
      // The API answers 409, without a field, when the email already has an account.
      if (error instanceof ApiError && error.status === 409) {
        form.setError('email', { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(error, registerFields, form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <div className="grid items-start gap-4 @sm/field-group:grid-cols-2">
              <TextField<RegisterInput>
                name="organisation_name"
                label="Organisation name"
                placeholder="Acme Inc."
                autoComplete="organization"
                required
              />
              <TextField<RegisterInput>
                name="name"
                label="Your full name"
                placeholder="Jane Doe"
                autoComplete="name"
                required
              />
              <TextField<RegisterInput>
                name="email"
                type="email"
                label="Work email"
                placeholder="you@company.com"
                autoComplete="email"
                required
              />
              <PasswordField<RegisterInput>
                name="password"
                label="Password"
                placeholder="Create a password"
                autoComplete="new-password"
                required
                description={<PasswordLengthHint<RegisterInput> name="password" minLength={NEW_PASSWORD_MIN_LENGTH} />}
              />
            </div>
            <div className="grid items-start gap-4 @sm/field-group:grid-cols-2 @lg/field-group:grid-cols-3">
              <div className="@sm/field-group:col-span-2 @lg/field-group:col-span-1">
                <TextField<RegisterInput>
                  name="industry"
                  label="Industry (optional)"
                  placeholder="e.g. Software"
                  autoComplete="off"
                />
              </div>
              <TextField<RegisterInput>
                name="website"
                type="url"
                label="Website"
                placeholder="example.com"
                autoComplete="url"
              />
              <TextField<RegisterInput>
                name="phone"
                type="tel"
                label="Phone (optional)"
                placeholder="+1 (555) 000-0000"
                autoComplete="tel"
              />
            </div>
            <FormError />
            <SubmitButton pendingLabel="Sending your request…">Send request</SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
