'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useId } from 'react';
import { Controller, FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Field, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useInviteMember } from '../api/hooks/useInviteMember';
import { useRoles } from '../api/hooks/useRoles';
import { inviteMemberFields, inviteMemberSchema, type InviteMemberInput } from '../schema';
import type { InviteLink } from '../types';

export function InviteMemberForm({ onInvited }: { onInvited: (invite: InviteLink) => void }) {
  const inviteMember = useInviteMember();
  const roles = useRoles();
  const id = useId();
  const form = useForm<InviteMemberInput>({
    resolver: zodResolver(inviteMemberSchema),
    defaultValues: { email: '', role_id: '' },
  });

  const items = (roles.data?.items ?? []).map((role) => ({ value: role.id, label: role.name }));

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
              <Field data-invalid={fieldState.invalid}>
                <FieldLabel htmlFor={id}>Role</FieldLabel>
                <Select
                  items={items}
                  value={field.value || null}
                  onValueChange={(value) => field.onChange(value ?? '')}
                >
                  <SelectTrigger
                    id={id}
                    ref={field.ref}
                    onBlur={field.onBlur}
                    className="w-full"
                    disabled={!roles.data}
                    aria-invalid={fieldState.invalid}
                    aria-describedby={fieldState.error ? `${id}-error` : undefined}
                  >
                    <SelectValue placeholder={roles.isPending ? 'Loading roles…' : 'Choose a role'} />
                  </SelectTrigger>
                  <SelectContent>
                    {items.map(({ value, label }) => (
                      <SelectItem key={value} value={value}>
                        {label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <FieldError id={`${id}-error`} errors={[fieldState.error]} />
              </Field>
            )}
          />
          {roles.error && <p role="alert">{roles.error.message}</p>}
          <FormError />
          <SubmitButton pendingLabel="Creating invite…">Create invite link</SubmitButton>
        </FieldGroup>
      </form>
    </FormProvider>
  );
}
