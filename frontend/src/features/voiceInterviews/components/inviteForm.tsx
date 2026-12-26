'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, useFormContext, useFormState } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useProctoringOptions } from '../api/hooks/useProctoringOptions';
import { inviteSchema, type InviteFormInput } from '../schema';
import type { InvitationInput } from '../types';

type InviteFormProps = { onSubmit: (input: InvitationInput) => Promise<unknown> };

/** Only for a person in a hiring process: the API takes the time and the length from their interview round. */
export function InviteForm({ onSubmit }: InviteFormProps) {
  const form = useForm<InviteFormInput>({
    resolver: zodResolver(inviteSchema),
    mode: 'all',
    defaultValues: { isProctored: false },
  });

  const submit = async ({ isProctored }: InviteFormInput) => {
    try {
      await onSubmit({ proctoring: { is_enabled: isProctored } });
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
            <ProctoringOption />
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

/** Off until the server says that it can check a camera. */
function ProctoringOption() {
  const { register } = useFormContext<InviteFormInput>();
  const { data, error } = useProctoringOptions();
  let description =
    'We ask the candidate to agree. Then software looks at their camera and notes things such as a second person or a phone, for you to review. They can say no and still take the interview.';
  if (error) description = 'We could not load this option. Close this window and open it again to try once more.';
  else if (data && !data.can_proctor) description = 'This server is not set up for camera checks.';
  return (
    <OptionCard {...register('isProctored')} disabled={!data?.can_proctor} description={description}>
      Enable proctoring
    </OptionCard>
  );
}
