'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlusIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';
import { Controller, FormProvider, useFieldArray, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Modal, ModalCancel, ModalFooter } from '@/components/modal';
import { Panel } from '@/components/panel';
import { PercentStepper } from '@/components/percentStepper';
import { Button } from '@/components/ui/button';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { interviewerRoleLabels } from '@/lib/interviewerRole';
import { notify } from '@/lib/notify';

import { useSaveInterviewers } from '../../api/hooks/useChangeRounds';
import {
  interviewersSchema,
  MAX_INTERVIEWERS,
  toInterviewersInput,
  toInterviewersPayload,
  type InterviewersInput,
} from '../../schema';
import { INTERVIEWER_ROLES, type InterviewSetup } from '../../types';

const ROLE_OPTIONS = INTERVIEWER_ROLES.map((value) => ({ value, label: interviewerRoleLabels[value] }));

type InterviewersPanelProps = { campaignId: string; stepId: string; setup: InterviewSetup; canEdit: boolean };

/** Who asks what in the AI interview. AI writes their questions during the interview. */
export function InterviewersPanel({ canEdit, setup, ...props }: InterviewersPanelProps) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <Panel as="div">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h3>Who asks the questions</h3>
        {canEdit && (
          <Button type="button" variant="outline" onClick={() => setIsOpen(true)}>
            Change<span className="sr-only"> the interviewers</span>
          </Button>
        )}
      </div>
      <ol className="list-decimal space-y-1 pl-5">
        {setup.interviewers.map(({ role, section }) => (
          <li key={role} className="wrap-anywhere">
            <strong>{interviewerRoleLabels[role]}</strong>: {section}
          </li>
        ))}
      </ol>
      <p className="text-muted-foreground">
        {setup.resume_percent
          ? `About ${setup.resume_percent}% of the questions are about the person's own resume.`
          : 'No questions about the resume.'}
      </p>
      <Modal
        open={isOpen}
        onOpenChange={setIsOpen}
        size="lg"
        title="Who asks the questions"
        description="They speak in this order. AI writes the questions of each one during the interview."
      >
        <InterviewersForm {...props} setup={setup} onSaved={() => setIsOpen(false)} />
      </Modal>
    </Panel>
  );
}

type InterviewersFormProps = Omit<InterviewersPanelProps, 'canEdit'> & { onSaved: () => void };

function InterviewersForm({ campaignId, stepId, setup, onSaved }: InterviewersFormProps) {
  const saveInterviewers = useSaveInterviewers(campaignId);
  const form = useForm<InterviewersInput>({
    resolver: zodResolver(interviewersSchema),
    defaultValues: toInterviewersInput(setup),
    mode: 'all',
  });
  const { fields, append, remove } = useFieldArray({ control: form.control, name: 'interviewers' });

  const save = async (values: InterviewersInput) => {
    try {
      await saveInterviewers.mutateAsync({ stepId, setup: toInterviewersPayload(values, setup) });
      notify.success('Interviewers saved.');
      onSaved();
    } catch (error) {
      applyServerErrors(error, [], form.setError);
    }
  };
  const addInterviewer = () => {
    const used = form.getValues('interviewers').map(({ role }) => role);
    append({ saved_role: '', role: INTERVIEWER_ROLES.find((role) => !used.includes(role)) ?? 'hr', section: '' });
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(save)}>
        <FormFields>
          <div className="flex flex-col gap-5 pb-5">
            <ol className="flex flex-col gap-3">
              {fields.map((field, index) => (
                <li key={field.id} className="flex flex-col gap-4 rounded-lg border p-4">
                  <div className="grid items-start gap-4 sm:grid-cols-2">
                    <SelectField<InterviewersInput>
                      name={`interviewers.${index}.role`}
                      label={`Interviewer ${index + 1}`}
                      options={ROLE_OPTIONS}
                    />
                    <TextField<InterviewersInput>
                      name={`interviewers.${index}.section`}
                      label="Part of the interview"
                      placeholder="Job skills"
                      autoComplete="off"
                      maxLength={120}
                      required
                    />
                  </div>
                  {fields.length > 1 && (
                    <Button type="button" variant="ghost" className="self-end" onClick={() => remove(index)}>
                      <Trash2Icon aria-hidden />
                      Remove
                      <span className="sr-only"> interviewer {index + 1}</span>
                    </Button>
                  )}
                </li>
              ))}
            </ol>
            {fields.length < MAX_INTERVIEWERS && (
              <Button type="button" variant="outline" className="self-start" onClick={addInterviewer}>
                <PlusIcon aria-hidden />
                Add an interviewer
              </Button>
            )}
            <div className="flex flex-col gap-1.5">
              <p className="font-bold">Questions about the person&rsquo;s own resume</p>
              <Controller
                control={form.control}
                name="resume_percent"
                render={({ field }) => (
                  <PercentStepper
                    label="share of resume questions"
                    value={field.value}
                    max={50}
                    onValueChange={field.onChange}
                  />
                )}
              />
              <p className="text-muted-foreground">The other questions are about the job.</p>
            </div>
            <FormError />
          </div>
        </FormFields>
        <ModalFooter isBusy={form.formState.isSubmitting}>
          <ModalCancel />
          <SubmitButton pendingLabel="Saving…">Save interviewers</SubmitButton>
        </ModalFooter>
      </form>
    </FormProvider>
  );
}
