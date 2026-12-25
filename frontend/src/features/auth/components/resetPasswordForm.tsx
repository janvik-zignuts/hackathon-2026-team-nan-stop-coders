'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useResetPassword } from '../api/hooks/useResetPassword';
import { resetPasswordFields, resetPasswordSchema, type ResetPasswordInput } from '../schema';
import { NewPasswordFields } from './newPasswordFields';

type ResetPasswordFormProps = {
  token: string;
  onSaved: () => void;
  /** The link cannot be used, so sending the form again could never succeed. */
  onLinkRefused: () => void;
};

export function ResetPasswordForm({ token, onSaved, onLinkRefused }: ResetPasswordFormProps) {
  const resetPassword = useResetPassword();
  const form = useForm<ResetPasswordInput>({
    resolver: zodResolver(resetPasswordSchema),
    mode: 'all',
    defaultValues: { new_password: '', confirm_password: '' },
  });

  const onSubmit = async ({ new_password }: ResetPasswordInput) => {
    try {
      await resetPassword.mutateAsync({ token, new_password });
      onSaved();
    } catch (error) {
      // 400: used, replaced or expired. A 422 on the token: the address was cut off.
      if (error instanceof ApiError && (error.status === 400 || error.fieldErrors.token)) onLinkRefused();
      else applyServerErrors(error, resetPasswordFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <FormError />
            <NewPasswordFields />
            <SubmitButton pendingLabel="Saving…">Save password</SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
