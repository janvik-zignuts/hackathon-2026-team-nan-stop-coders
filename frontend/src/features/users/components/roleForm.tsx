'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldError, FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useCreateRole } from '../api/hooks/useCreateRole';
import { useUpdateRole } from '../api/hooks/useUpdateRole';
import { roleFields, roleSchema, type RoleInput } from '../schema';
import type { ModuleOption, Role } from '../types';
import { PermissionPicker } from './permissionPicker';

type RoleFormProps = {
  modules: readonly ModuleOption[];
  /** Omit to create a role. */
  role?: Role;
  onSaved: () => void;
};

export function RoleForm({ modules, role, onSaved }: RoleFormProps) {
  const createRole = useCreateRole();
  const updateRole = useUpdateRole();
  const form = useForm<RoleInput>({
    resolver: zodResolver(roleSchema),
    mode: 'all',
    defaultValues: {
      name: role?.name ?? '',
      description: role?.description ?? '',
      permissions: role?.permissions ?? [],
    },
  });

  const onSubmit = async (values: RoleInput) => {
    try {
      if (role) await updateRole.mutateAsync({ id: role.id, input: values });
      else await createRole.mutateAsync(values);
      notify.success(role ? 'Role saved.' : 'Role created.');
      onSaved();
    } catch (error) {
      applyServerErrors(error, roleFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate className="flex flex-col gap-4" onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <TextField<RoleInput>
              name="name"
              label="Role name"
              placeholder="e.g. Screener"
              autoComplete="off"
              required
            />
            <TextField<RoleInput>
              name="description"
              label="Description (optional)"
              placeholder="What is this role for?"
              autoComplete="off"
            />
            <Controller
              control={form.control}
              name="permissions"
              render={({ field, fieldState }) => (
                <div className="flex flex-col gap-2">
                  <PermissionPicker modules={modules} value={field.value} onChange={field.onChange} />
                  <FieldError errors={[fieldState.error]} />
                </div>
              )}
            />
            <FormError />
          </FieldGroup>
        </FormFields>
        <ModalFooter isBusy={form.formState.isSubmitting}>
          <ModalCancel />
          <SubmitButton pendingLabel="Saving…">{role ? 'Save changes' : 'Create role'}</SubmitButton>
        </ModalFooter>
      </form>
    </FormProvider>
  );
}
