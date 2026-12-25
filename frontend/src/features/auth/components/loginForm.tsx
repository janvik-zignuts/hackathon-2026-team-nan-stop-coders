'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useLogin } from '../api/hooks/useLogin';
import { loginFields, loginSchema, type LoginInput } from '../schema';

export function LoginForm() {
  const login = useLogin();
  const form = useForm<LoginInput>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });

  const onSubmit = async (values: LoginInput) => {
    try {
      await login.mutateAsync(values);
      // Redirect here after login.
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
          {login.isSuccess && <p role="status">Login successful.</p>}
          <SubmitButton>Login</SubmitButton>
        </FieldGroup>
      </form>
    </FormProvider>
  );
}
