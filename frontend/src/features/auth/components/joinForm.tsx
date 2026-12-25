'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { PasswordField } from '@/components/form/passwordField';
import { PasswordLengthHint } from '@/components/form/passwordLengthHint';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useAcceptInvite, type JoinResult } from '../api/hooks/useAcceptInvite';
import { createJoinSchema, joinFields, NEW_PASSWORD_MIN_LENGTH, type JoinInput } from '../schema';
import type { InvitePreview } from '../types';

type JoinFormProps = {
  token: string;
  invite: InvitePreview;
  onJoined: (result: JoinResult) => void;
  /** The link stopped working while the form was open, so sending the form again cannot succeed. */
  onUnusable: (reason: 'invalid' | 'expired') => void;
};

/** Asks only for what this invite needs: an existing account, or a name already given, is not asked again. */
export function JoinForm({ token, invite, onJoined, onUnusable }: JoinFormProps) {
  const acceptInvite = useAcceptInvite();
  const form = useForm<JoinInput>({
    resolver: zodResolver(createJoinSchema(invite)),
    mode: 'all',
    defaultValues: { organisation_name: invite.organisation_name, name: '', password: '' },
  });

  const onSubmit = async (values: JoinInput) => {
    try {
      onJoined(await acceptInvite.mutateAsync({ token, invite, values }));
    } catch (error) {
      if (error instanceof ApiError && (error.status === 404 || error.status === 410)) {
        onUnusable(error.status === 410 ? 'expired' : 'invalid');
        return;
      }
      // The API answers 400, without a field, when the existing password is wrong.
      if (invite.has_account && error instanceof ApiError && error.status === 400) {
        form.setError('password', { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(error, joinFields, form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        {/* Tells password managers which account the password is for. */}
        <input type="email" autoComplete="username" value={invite.email} readOnly hidden />
        <FieldGroup>
          {invite.is_owner && (
            <TextField<JoinInput>
              name="organisation_name"
              label="Organisation name"
              placeholder="Acme Inc."
              autoComplete="organization"
              required
            />
          )}
          {invite.has_account ? (
            <PasswordField<JoinInput>
              name="password"
              label="Your current password"
              placeholder="Enter your password"
              autoComplete="current-password"
              required
            />
          ) : (
            <>
              {!invite.name && (
                <TextField<JoinInput>
                  name="name"
                  label="Your full name"
                  placeholder="Jane Doe"
                  autoComplete="name"
                  required
                />
              )}
              <PasswordField<JoinInput>
                name="password"
                label="Password"
                placeholder="Create a password"
                autoComplete="new-password"
                required
                description={<PasswordLengthHint<JoinInput> name="password" minLength={NEW_PASSWORD_MIN_LENGTH} />}
              />
            </>
          )}
          <FormError />
          <SubmitButton pendingLabel="Setting up your account…">{getSubmitLabel(invite)}</SubmitButton>
        </FieldGroup>
      </form>
    </FormProvider>
  );
}

function getSubmitLabel({ has_account, is_owner }: InvitePreview) {
  if (has_account) return 'Accept invite';
  return is_owner ? 'Set password' : 'Create account';
}
