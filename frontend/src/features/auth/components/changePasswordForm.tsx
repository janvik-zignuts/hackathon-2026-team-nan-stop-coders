'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { PasswordField } from '@/components/form/passwordField';
import { SubmitButton } from '@/components/form/submitButton';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useChangePassword } from '../api/hooks/useChangePassword';
import { changePasswordFields, changePasswordSchema, type ChangePasswordInput } from '../schema';
import { NewPasswordFields } from './newPasswordFields';

export function ChangePasswordForm({ email }: { email: string }) {
  const changePassword = useChangePassword();
  const form = useForm<ChangePasswordInput>({
    resolver: zodResolver(changePasswordSchema),
    mode: 'all',
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  });

  const onSubmit = async ({ current_password, new_password }: ChangePasswordInput) => {
    try {
      await changePassword.mutateAsync({ current_password, new_password });
      form.reset();
      notify.success('Your password was changed. Your other devices were logged out.');
    } catch (error) {
      // The API answers 400, without a field, when the current password is wrong.
      if (error instanceof ApiError && error.status === 400) {
        form.setError('current_password', { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(error, changePasswordFields, form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        {/* Tells password managers which account the password is for. */}
        <input type="email" autoComplete="username" value={email} readOnly hidden />
        <FormFields>
          <FieldGroup>
            <FormError />
            <PasswordField<ChangePasswordInput>
              name="current_password"
              label="Current password"
              placeholder="Enter your password"
              autoComplete="current-password"
              required
            />
            <NewPasswordFields />
            <SubmitButton className="self-start" pendingLabel="Changing…">
              Change password
            </SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
