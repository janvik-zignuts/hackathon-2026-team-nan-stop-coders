'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import Link from 'next/link';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { PasswordField } from '@/components/form/passwordField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useLogin } from '../api/hooks/useLogin';
import { getForgotPasswordPath } from '../paths';
import { loginFields, loginSchema, type LoginInput } from '../schema';
import type { LoginPortal } from '../types';

/** Does not redirect: GuestGuard does, as soon as `useLogin` stores the session. */
export function LoginForm({ portal }: { portal: LoginPortal }) {
  const login = useLogin();
  const form = useForm<LoginInput>({
    resolver: zodResolver(loginSchema),
    mode: 'all',
    defaultValues: { email: '', password: '' },
  });

  const onSubmit = async (values: LoginInput) => {
    try {
      await login.mutateAsync({ ...values, portal });
    } catch (error) {
      applyServerErrors(error, loginFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <FormError />
            <TextField<LoginInput>
              name="email"
              type="email"
              label="Work email"
              placeholder="you@company.com"
              autoComplete="email"
              required
            />
            <PasswordField<LoginInput>
              name="password"
              label="Password"
              placeholder="Enter your password"
              autoComplete="current-password"
              required
              labelAction={
                <Button
                  variant="link"
                  className="px-0 font-bold"
                  nativeButton={false}
                  render={<Link href={getForgotPasswordPath(portal)} />}
                >
                  Forgot password?
                </Button>
              }
            />
            <SubmitButton pendingLabel="Logging in…">Log in</SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
