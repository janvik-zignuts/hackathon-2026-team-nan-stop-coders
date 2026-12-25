'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useOpenInvitation } from '../api/hooks/useOpenInvitation';
import { joinFields, joinSchema, type JoinInput, type JoinValues } from '../schema';

export function JoinForm() {
  const openInvitation = useOpenInvitation();
  const form = useForm<JoinInput, unknown, JoinValues>({
    resolver: zodResolver(joinSchema),
    defaultValues: { code: '' },
  });

  const onSubmit = async ({ code }: JoinValues) => {
    try {
      await openInvitation.mutateAsync(code);
    } catch (error) {
      applyServerErrors(error, joinFields, form.setError);
    }
  };

  return (
    <div className="m-auto flex w-full max-w-110 flex-col gap-6">
      <div className="space-y-2">
        <h1>Join your interview</h1>
        <p className="text-muted-foreground">Type the code from your invitation. You do not need an account.</p>
      </div>
      <FormProvider {...form}>
        <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
          <FormFields>
            <FieldGroup>
              <FormError />
              <TextField<JoinInput>
                name="code"
                label="Invitation code"
                placeholder="K7M2QP"
                autoComplete="one-time-code"
                autoCapitalize="characters"
                spellCheck={false}
                maxLength={12}
                className="font-extrabold tracking-widest uppercase placeholder:font-normal"
                required
              />
              <SubmitButton pendingLabel="Checking…">Continue</SubmitButton>
            </FieldGroup>
          </FormFields>
        </form>
      </FormProvider>
      <p className="text-muted-foreground">
        No code? Open the link in your invitation. It opens your interview directly.
      </p>
    </div>
  );
}
