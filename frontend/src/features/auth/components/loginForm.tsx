'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import type { AccountType } from '@/lib/rbac/roles';

import { useLogin } from '../api/hooks/useLogin';
import { loginFields, loginSchema, type LoginInput } from '../schema';

type LoginFormProps = {
  accountType: AccountType;
  /** Test account to start with. Leave out for empty fields. */
  defaultValues?: LoginInput;
};

/** Does not redirect: GuestGuard does, as soon as `useLogin` stores the session. */
export function LoginForm({ accountType, defaultValues }: LoginFormProps) {
  const login = useLogin();
  const form = useForm<LoginInput>({
    resolver: zodResolver(loginSchema),
    defaultValues: defaultValues ?? { email: '', password: '' },
  });

  const onSubmit = async (values: LoginInput) => {
    try {
      await login.mutateAsync({ ...values, account_type: accountType });
    } catch (error) {
      applyServerErrors(error, loginFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FieldGroup>
          <TextField<LoginInput> name="email" type="email" label="Email" autoComplete="email" />
          <TextField<LoginInput> name="password" type="password" label="Password" autoComplete="current-password" />
          <FormError />
          <SubmitButton size="lg">Log in</SubmitButton>
        </FieldGroup>
      </form>
    </FormProvider>
  );
}
