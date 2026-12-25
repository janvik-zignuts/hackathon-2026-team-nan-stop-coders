'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useUpdateProfile } from '../api/hooks/useUpdateProfile';
import { profileFields, profileSchema, type ProfileInput } from '../schema';

export function ProfileForm({ name }: { name: string }) {
  const updateProfile = useUpdateProfile();
  const form = useForm<ProfileInput>({
    resolver: zodResolver(profileSchema),
    mode: 'all',
    defaultValues: { name },
  });

  const onSubmit = async (values: ProfileInput) => {
    try {
      const { user } = await updateProfile.mutateAsync(values);
      form.reset({ name: user.name });
      notify.success('Your name was saved.');
    } catch (error) {
      applyServerErrors(error, profileFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <FormError />
            <TextField<ProfileInput> name="name" label="Your full name" autoComplete="name" required />
            <SubmitButton className="self-start" pendingLabel="Saving…">
              Save name
            </SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
