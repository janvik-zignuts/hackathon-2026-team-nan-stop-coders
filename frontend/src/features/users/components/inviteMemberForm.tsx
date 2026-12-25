'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { SelectField } from '@/components/selectField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useInviteMember } from '../api/hooks/useInviteMember';
import { useRoles } from '../api/hooks/useRoles';
import { inviteMemberFields, inviteMemberSchema, type InviteMemberInput } from '../schema';
import type { InviteLink } from '../types';

export function InviteMemberForm({ onInvited }: { onInvited: (invite: InviteLink) => void }) {
  const inviteMember = useInviteMember();
  const roles = useRoles();
  const form = useForm<InviteMemberInput>({
    resolver: zodResolver(inviteMemberSchema),
    mode: 'all',
    defaultValues: { email: '', role_id: '' },
  });

  const options = (roles.data?.items ?? []).map((role) => ({ value: role.id, label: role.name }));

  const onSubmit = async (values: InviteMemberInput) => {
    try {
      onInvited(await inviteMember.mutateAsync(values));
    } catch (error) {
      applyServerErrors(error, inviteMemberFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FieldGroup>
          <TextField<InviteMemberInput>
            name="email"
            type="email"
            label="Work email"
            placeholder="you@company.com"
            autoComplete="off"
            required
          />
          <Controller
            control={form.control}
            name="role_id"
            render={({ field, fieldState }) => (
              <SelectField
                ref={field.ref}
                label="Role"
                required
                options={options}
                value={field.value || null}
                onValueChange={(value) => field.onChange(value ?? '')}
                onBlur={field.onBlur}
                disabled={!roles.data}
                placeholder={roles.isPending ? 'Loading roles…' : 'Choose a role'}
                error={fieldState.error}
              />
            )}
          />
          {roles.error && <p role="alert">{roles.error.message}</p>}
          <FormError />
          <ModalFooter isBusy={form.formState.isSubmitting}>
            <ModalCancel />
            <SubmitButton pendingLabel="Creating invite…">Create invite link</SubmitButton>
          </ModalFooter>
        </FieldGroup>
      </form>
    </FormProvider>
  );
}
