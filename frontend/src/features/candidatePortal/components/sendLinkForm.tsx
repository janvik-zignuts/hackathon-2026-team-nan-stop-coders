'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useSendLink } from '../api/hooks/useSendLink';
import { linkSchema, type LinkInput } from '../schema';

/** For someone who applied already and lost their personal link. */
export function SendLinkForm({ slug }: { slug: string }) {
  const form = useForm<LinkInput>({ resolver: zodResolver(linkSchema), mode: 'all', defaultValues: { email: '' } });
  const send = useSendLink(slug);

  if (send.isSuccess) {
    return <p role="status">If you applied with {send.variables}, your link is on its way. Check your email.</p>;
  }

  const submit = async ({ email }: LinkInput) => {
    try {
      await send.mutateAsync(email);
    } catch (error) {
      applyServerErrors(error, ['email'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <TextField<LinkInput> name="email" type="email" label="Email you applied with" autoComplete="email" />
            <FormError />
            <SubmitButton pendingLabel="Sending…" variant="outline" className="self-start max-sm:w-full">
              Send my link
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
