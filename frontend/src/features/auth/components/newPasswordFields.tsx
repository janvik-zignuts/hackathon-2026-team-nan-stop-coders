'use client';

import { useEffect } from 'react';
import { useFormContext, useWatch } from 'react-hook-form';

import { PasswordField } from '@/components/form/passwordField';
import { PasswordLengthHint } from '@/components/form/passwordLengthHint';

import { NEW_PASSWORD_MIN_LENGTH } from '../schema';

type NewPasswordPair = { new_password: string; confirm_password: string };

/** A new password and its repeat, for any form with these two fields. Use inside FormProvider. */
export function NewPasswordFields() {
  const { control, getValues, trigger } = useFormContext<NewPasswordPair>();

  // Editing the first password must also update "do not match" under the second one.
  const newPassword = useWatch({ control, name: 'new_password' });
  useEffect(() => {
    if (getValues('confirm_password')) void trigger('confirm_password');
  }, [newPassword, getValues, trigger]);

  return (
    <>
      <PasswordField<NewPasswordPair>
        name="new_password"
        label="New password"
        placeholder="Create a password"
        autoComplete="new-password"
        required
        description={<PasswordLengthHint<NewPasswordPair> name="new_password" minLength={NEW_PASSWORD_MIN_LENGTH} />}
      />
      <PasswordField<NewPasswordPair>
        name="confirm_password"
        label="Type it again"
        placeholder="Repeat the password"
        autoComplete="new-password"
        required
      />
    </>
  );
}
