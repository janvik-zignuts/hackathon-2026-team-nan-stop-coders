'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { canGiveRole } from '../access';
import { useSetMemberRoles } from '../api/hooks/useSetMemberRoles';
import { memberRolesFields, memberRolesSchema, type MemberRolesInput } from '../schema';
import type { Member, ModuleOption, Role } from '../types';
import { CheckRow } from './checkRow';

type MemberRolesFormProps = {
  member: Member;
  roles: readonly Role[];
  modules: readonly ModuleOption[];
  onSaved: () => void;
};

export function MemberRolesForm({ member, roles, modules, onSaved }: MemberRolesFormProps) {
  const setRoles = useSetMemberRoles();
  const form = useForm<MemberRolesInput>({
    resolver: zodResolver(memberRolesSchema),
    mode: 'all',
    defaultValues: { role_ids: member.roles.map(({ id }) => id) },
  });

  const onSubmit = async ({ role_ids }: MemberRolesInput) => {
    try {
      await setRoles.mutateAsync({ id: member.id, roleIds: role_ids });
      notify.success('Roles saved.');
      onSaved();
    } catch (error) {
      applyServerErrors(error, memberRolesFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate className="flex flex-col gap-4" onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <Controller
              control={form.control}
              name="role_ids"
              render={({ field, fieldState }) => (
                <fieldset className="flex min-w-0 flex-col gap-2">
                  <legend className="sr-only">Roles</legend>
                  {roles.map((role) => (
                    <CheckRow
                      key={role.id}
                      label={role.name}
                      description={role.description}
                      checked={field.value.includes(role.id)}
                      disabled={!field.value.includes(role.id) && !canGiveRole(role, modules)}
                      onCheckedChange={(isOn) =>
                        field.onChange(isOn ? [...field.value, role.id] : field.value.filter((id) => id !== role.id))
                      }
                    />
                  ))}
                  <FieldError errors={[fieldState.error]} />
                </fieldset>
              )}
            />
            <FormError />
          </div>
        </FormFields>
        <ModalFooter isBusy={form.formState.isSubmitting}>
          <ModalCancel />
          <SubmitButton pendingLabel="Saving…">Save roles</SubmitButton>
        </ModalFooter>
      </form>
    </FormProvider>
  );
}
