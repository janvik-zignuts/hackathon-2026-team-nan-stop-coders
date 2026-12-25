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
import { askedByLabels } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { interviewQuestionSchema, type InterviewQuestionFormInput } from '../../schema';
import type { Skill } from '../../types';
import { useUnsavedChanges } from './unsavedChanges';

const ASKED_BY = (['hr', 'domain', 'manager'] as const).map((value) => ({ value, label: askedByLabels[value] }));

type FormProps = { campaignId: string; skills: Skill[]; onDone: () => void };

export function InterviewQuestionForm({ campaignId, skills, onDone }: FormProps) {
  const form = useForm<InterviewQuestionFormInput>({
    resolver: zodResolver(interviewQuestionSchema),
    mode: 'all',
    defaultValues: { skillId: skills.length === 1 ? skills[0].id : '', askedBy: 'domain', body: '', followUp: '' },
  });
  const add = useAddInterviewQuestion(campaignId);
  useUnsavedChanges(form.formState.isDirty);

  const submit = async ({ skillId, askedBy, body, followUp }: InterviewQuestionFormInput) => {
    try {
      await add.mutateAsync({
        skill_id: skillId,
        asked_by: askedBy,
        body,
        ...(followUp && { follow_up: followUp }),
      });
      notify.success('Question added.');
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
              <SubmitButton pendingLabel="Adding…" className="max-sm:w-full">
                Add question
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
