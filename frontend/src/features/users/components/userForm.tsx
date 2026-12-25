'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useCreateUser } from '../api/hooks/useCreateUser';
import { useUpdateUser } from '../api/hooks/useUpdateUser';
import { userFields, userSchema, type UserInput } from '../schema';
import type { User } from '../types';

type UserFormProps = {
  /** Omit to create a user; pass one to edit it. */
  user?: User;
  onSuccess: () => void;
};

export function UserForm({ user, onSuccess }: UserFormProps) {
  const createUser = useCreateUser();
  const updateUser = useUpdateUser();
  const isEditing = !!user;

  const form = useForm<UserInput>({
    resolver: zodResolver(userSchema),
    defaultValues: { name: user?.name ?? '', email: user?.email ?? '' },
  });

  const onSubmit = async (values: UserInput) => {
    try {
      if (user) {
        await updateUser.mutateAsync({ id: user.id, patch: values });
      } else {
        await createUser.mutateAsync(values);
      }
      onSuccess();
    } catch (error) {
      applyServerErrors(error, userFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FieldGroup>
          <TextField<UserInput> name="name" label="Name" autoComplete="name" />
          <TextField<UserInput> name="email" type="email" label="Email" autoComplete="email" />
          <FormError />
          <SubmitButton>{isEditing ? 'Save changes' : 'Add user'}</SubmitButton>
        </FieldGroup>
      </form>
    </FormProvider>
  );
}
