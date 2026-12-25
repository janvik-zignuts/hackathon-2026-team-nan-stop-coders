'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { formatRecent } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useUpdateInterviewer } from '../api/hooks/useUpdateInterviewer';
import { interviewerFields, interviewerSchema, toInterviewerInput, type InterviewerInput } from '../schema';
import type { Interviewer } from '../types';
import { InterviewerFields } from './interviewerFields';
import { PublishPanel } from './publishPanel';

type InterviewerEditorProps = {
  interviewer: Interviewer;
  onPublish: () => void;
  onDelete: () => void;
  onDirtyChange: (isDirty: boolean) => void;
};

/** The draft of one interviewer. Give it `key={interviewer.id}`. */
export function InterviewerEditor({ interviewer, ...actions }: InterviewerEditorProps) {
  const updateInterviewer = useUpdateInterviewer();
  const form = useForm<InterviewerInput>({
    resolver: zodResolver(interviewerSchema),
    mode: 'all',
    // Follows the server, without losing what is being typed.
    values: toInterviewerInput(interviewer.draft),
    resetOptions: { keepDirtyValues: true },
  });

  const onSubmit = async (values: InterviewerInput) => {
    // Only what changed is sent.
    const saved = toInterviewerInput(interviewer.draft);
    const changes: Partial<InterviewerInput> = Object.fromEntries(
      interviewerFields.filter((field) => values[field] !== saved[field]).map((field) => [field, values[field]]),
    );
    if (Object.keys(changes).length === 0) {
      form.reset(saved);
      return notify.info('Nothing has changed.');
    }
    try {
      const updated = await updateInterviewer.mutateAsync([interviewer.id, changes]);
      form.reset(toInterviewerInput(updated.draft));
      notify.success('Draft saved.');
    } catch (error) {
      applyServerErrors(error, interviewerFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <SplitLayout>
        <Panel aria-labelledby="interviewer-draft">
          <div className="space-y-1">
            <h2 id="interviewer-draft">Draft</h2>
            <p className="text-muted-foreground">Last saved: {formatRecent(interviewer.updated_at)}</p>
          </div>
          <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
            <FormFields>
              <FieldGroup className="gap-4">
                <InterviewerFields />
                <FormError />
                <SubmitButton pendingLabel="Saving…" className="self-start">
                  Save draft
                </SubmitButton>
              </FieldGroup>
            </FormFields>
          </form>
        </Panel>
        <PublishPanel interviewer={interviewer} {...actions} />
      </SplitLayout>
    </FormProvider>
  );
}
