'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useCreateInterviewer } from '../api/hooks/useCreateInterviewer';
import { interviewerFields, interviewerSchema, NEW_INTERVIEWER, type InterviewerInput } from '../schema';
import type { Interviewer } from '../types';
import { InterviewerFields } from './interviewerFields';

export function CreateInterviewerForm({ onCreated }: { onCreated: (interviewer: Interviewer) => void }) {
  const createInterviewer = useCreateInterviewer();
  const form = useForm<InterviewerInput>({
    resolver: zodResolver(interviewerSchema),
    mode: 'all',
    defaultValues: NEW_INTERVIEWER,
  });

  const onSubmit = async (values: InterviewerInput) => {
    try {
      onCreated(await createInterviewer.mutateAsync(values));
    } catch (error) {
      applyServerErrors(error, interviewerFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <InterviewerFields />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">Create draft</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
