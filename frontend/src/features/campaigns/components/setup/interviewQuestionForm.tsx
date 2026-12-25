'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useAddInterviewQuestion } from '../../api/hooks/useAddInterviewQuestion';
import { useUpdateInterviewQuestion } from '../../api/hooks/useUpdateInterviewQuestion';
import { askedByLabels } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { interviewQuestionSchema, type InterviewQuestionFormInput } from '../../schema';
import type { InterviewQuestion, Skill } from '../../types';
import { useUnsavedChanges } from './unsavedChanges';

const ASKED_BY = (['hr', 'domain', 'manager'] as const).map((value) => ({ value, label: askedByLabels[value] }));

type FormProps = { campaignId: string; skills: Skill[]; question?: InterviewQuestion; onDone: () => void };

export function InterviewQuestionForm({ campaignId, skills, question, onDone }: FormProps) {
  const form = useForm<InterviewQuestionFormInput>({
    resolver: zodResolver(interviewQuestionSchema),
    mode: 'all',
    defaultValues: {
      skillId: question?.skill_id ?? (skills.length === 1 ? skills[0].id : ''),
      askedBy: question?.asked_by ?? 'domain',
      body: question?.body ?? '',
      followUp: question?.follow_up ?? '',
    },
  });
  const add = useAddInterviewQuestion(campaignId);
  const update = useUpdateInterviewQuestion(question?.id ?? '');
  useUnsavedChanges(form.formState.isDirty, () => [
    question ? 'the interview question you changed' : 'the new interview question',
  ]);

  const submit = async ({ skillId, askedBy, body, followUp }: InterviewQuestionFormInput) => {
    try {
      const content = { skill_id: skillId, asked_by: askedBy, body };
      if (question) await update.mutateAsync({ ...content, follow_up: followUp });
      else await add.mutateAsync({ ...content, ...(followUp && { follow_up: followUp }) });
      notify.success(question ? 'Question changed.' : 'Question added.');
      onDone();
    } catch (error) {
      applyApiErrors(error, { body: 'body', follow_up: 'followUp', skill_id: 'skillId' }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)} className="rounded-lg border p-4">
        <FormFields>
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-[repeat(auto-fit,minmax(min(12rem,100%),1fr))] items-start gap-4">
              <SelectField<InterviewQuestionFormInput>
                name="skillId"
                label="Skill"
                required
                options={skills.map((skill) => ({ value: skill.id, label: skill.name }))}
              />
              <SelectField<InterviewQuestionFormInput> name="askedBy" label="Asked as" options={ASKED_BY} required />
            </div>
            <TextAreaField<InterviewQuestionFormInput> name="body" label="Question" rows={3} required />
            <TextAreaField<InterviewQuestionFormInput> name="followUp" label="Follow-up question" isOptional rows={2} />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…" className="max-sm:w-full">
                {question ? 'Save question' : 'Add question'}
              </SubmitButton>
              <Button type="button" variant="outline" className="max-sm:w-full" onClick={onDone}>
                Cancel
              </Button>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
