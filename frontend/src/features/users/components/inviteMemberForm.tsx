'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, FormProvider, useForm, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { SelectField } from '@/components/selectField';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { canGiveRole } from '../access';
import { useInviteMember } from '../api/hooks/useInviteMember';
import { inviteMemberFields, inviteMemberSchema, type InviteMemberInput } from '../schema';
import type { ModuleOption, Role } from '../types';
import type { InviteResult } from './inviteResultModal';

type InviteMemberFormProps = {
  roles: readonly Role[];
  modules: readonly ModuleOption[];
  onInvited: (result: InviteResult) => void;
};

export function InviteMemberForm({ roles, modules, onInvited }: InviteMemberFormProps) {
  const inviteMember = useInviteMember();
  const form = useForm<InviteMemberInput>({
    resolver: zodResolver(inviteMemberSchema),
    mode: 'all',
    defaultValues: { email: '', role_id: '' },
  });

  const roleId = useWatch({ control: form.control, name: 'role_id' });
  const role = roles.find(({ id }) => id === roleId);
  const options = roles.map((item) => ({
    value: item.id,
    label: item.name,
    disabled: !canGiveRole(item, modules),
  }));

  const onSubmit = async (values: InviteMemberInput) => {
    try {
      onInvited({ invite: await inviteMember.mutateAsync(values), recipient: values.email });
    } catch (error) {
      applyServerErrors(error, inviteMemberFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate className="flex flex-col gap-4" onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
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
                  placeholder="Choose a role"
                  description={role?.description ?? undefined}
                  error={fieldState.error}
                />
              )}
            />
            <FormError />
          </FieldGroup>
        </FormFields>
        <ModalFooter isBusy={form.formState.isSubmitting}>
          <ModalCancel />
          <SubmitButton pendingLabel="Sending invite…">Send invite</SubmitButton>
        </ModalFooter>
      </form>
    </FormProvider>
  );
}
