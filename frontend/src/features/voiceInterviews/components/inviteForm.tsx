'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, useFormState } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { ProctoringOption } from '@/components/proctoringOption';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { useProctoringOptions } from '@/lib/hooks/useProctoringOptions';

import { inviteSchema, type InviteFormInput } from '../schema';
import type { Invitation, InvitationInput } from '../types';

type InviteFormProps = {
  /** The invitation that the new one replaces. */
  current: Invitation | null | undefined;
  onSubmit: (input: InvitationInput) => Promise<unknown>;
};

/** Only for a person in a hiring process: the API takes the time and the length from their interview round. */
export function InviteForm({ current, onSubmit }: InviteFormProps) {
  const proctoring = useProctoringOptions();
  const form = useForm<InviteFormInput>({
    resolver: zodResolver(inviteSchema),
    mode: 'all',
    defaultValues: { isProctored: !!current?.proctoring?.is_enabled },
  });

  const submit = async ({ isProctored }: InviteFormInput) => {
    try {
      await onSubmit({ proctoring: { is_enabled: isProctored }, questions: current?.questions ?? [] });
    } catch (error) {
      applyServerErrors(error, [], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4 pb-4">
            <Note>The time, the length and the questions come from the interview round.</Note>
            <ProctoringOption
              {...form.register('isProctored')}
              canProctor={proctoring.data?.can_proctor}
              hasError={!!proctoring.error}
            />
            <FormError />
          </div>
          <Footer />
        </FormFields>
      </form>
    </FormProvider>
  );
}

function Footer() {
  const { isSubmitting } = useFormState<InviteFormInput>();
  return (
    <ModalFooter isBusy={isSubmitting}>
      <ModalCancel />
      <SubmitButton pendingLabel="Creating…">Create link</SubmitButton>
    </ModalFooter>
  );
}
