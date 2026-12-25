'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useForgotPassword } from '../api/hooks/useForgotPassword';
import { forgotPasswordFields, forgotPasswordSchema, type ForgotPasswordInput } from '../schema';

export function ForgotPasswordForm({ onSent }: { onSent: (email: string) => void }) {
  const forgotPassword = useForgotPassword();
  const form = useForm<ForgotPasswordInput>({
    resolver: zodResolver(forgotPasswordSchema),
    mode: 'all',
    defaultValues: { email: '' },
  });

  const onSubmit = async (values: ForgotPasswordInput) => {
    try {
      await forgotPassword.mutateAsync(values);
      onSent(values.email);
    } catch (error) {
      applyServerErrors(error, forgotPasswordFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <FormError />
            <TextField<ForgotPasswordInput>
              name="email"
              type="email"
              label="Work email"
              placeholder="you@company.com"
              autoComplete="email"
              required
            />
            <SubmitButton pendingLabel="Sending…">Send the link</SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
