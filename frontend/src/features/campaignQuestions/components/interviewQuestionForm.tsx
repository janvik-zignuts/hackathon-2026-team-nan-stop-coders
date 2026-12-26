'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { INTERVIEWER_ROLES, interviewerRoleLabels } from '@/lib/interviewerRole';

import { useAddInterviewQuestion } from '../api/hooks/useAddInterviewQuestion';
import { useUpdateInterviewQuestion } from '../api/hooks/useUpdateInterviewQuestion';
import { DIFFICULTY_LABELS } from '../labels';
import { MAX_ANSWER_SECONDS, MAX_BODY, MAX_FOLLOW_UP, MIN_ANSWER_SECONDS } from '../limits';
import {
  getChanges,
  interviewQuestionFields,
  interviewQuestionSchema,
  toInterviewQuestionBody,
  toInterviewQuestionInput,
  type InterviewQuestionInput,
} from '../schema';
import { DIFFICULTIES, type InterviewQuestion, type JobSkill } from '../types';
import { PointsField } from './pointsField';

const ROLE_OPTIONS = INTERVIEWER_ROLES.map((value) => ({ value, label: interviewerRoleLabels[value] }));
const DIFFICULTY_OPTIONS = DIFFICULTIES.map((value) => ({ value, label: DIFFICULTY_LABELS[value] }));

type InterviewQuestionFormProps = {
  campaignId: string;
  /** The round that a new question goes to. */
  stepId: string | undefined;
  /** Null writes a new one. */
  question: InterviewQuestion | null;
  skills: readonly JobSkill[];
  onSaved: () => void;
};

export function InterviewQuestionForm({ campaignId, stepId, question, skills, onSaved }: InterviewQuestionFormProps) {
  const addQuestion = useAddInterviewQuestion(campaignId);
  const updateQuestion = useUpdateInterviewQuestion(campaignId);
  const form = useForm<InterviewQuestionInput>({
    resolver: zodResolver(interviewQuestionSchema),
    mode: 'all',
    defaultValues: toInterviewQuestionInput(question),
  });

  const onSubmit = async (values: InterviewQuestionInput) => {
    const body = toInterviewQuestionBody(values);
    try {
      if (question) {
        const changes = getChanges(body, toInterviewQuestionBody(toInterviewQuestionInput(question)));
        if (Object.keys(changes).length) await updateQuestion.mutateAsync({ id: question.id, body: changes });
      } else {
        await addQuestion.mutateAsync({ ...body, step_id: stepId });
      }
      onSaved();
    } catch (error) {
      applyServerErrors(error, interviewQuestionFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form
        method="post"
        noValidate
        onSubmit={(event) => {
          // React passes events of a pop-up on to the page around it, which can be a form too.
          event.stopPropagation();
          void form.handleSubmit(onSubmit)(event);
        }}
      >
        <FormFields>
          <FieldGroup>
            <TextAreaField<InterviewQuestionInput>
              name="body"
              label="Question"
              rows={4}
              maxLength={MAX_BODY}
              required
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField<InterviewQuestionInput> name="asked_by" label="Who asks it" options={ROLE_OPTIONS} />
              <SelectField<InterviewQuestionInput>
                name="skill_id"
                label="Skill it checks"
                placeholder="Choose a skill"
                options={skills.map(({ id, name }) => ({ value: id, label: name }))}
              />
              <SelectField<InterviewQuestionInput> name="difficulty" label="Difficulty" options={DIFFICULTY_OPTIONS} />
              <TextField<InterviewQuestionInput>
                name="answer_seconds"
                label="Time to answer, in seconds (optional)"
                description="After this time there is no follow-up question. Nobody is cut off."
                type="number"
                inputMode="numeric"
                min={MIN_ANSWER_SECONDS}
                max={MAX_ANSWER_SECONDS}
              />
            </div>
            <TextAreaField<InterviewQuestionInput>
              name="follow_up"
              label="Follow-up question"
              description="Asked at most once, after the answer."
              rows={2}
              maxLength={MAX_FOLLOW_UP}
              required
            />
            <PointsField />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">{question ? 'Save changes' : 'Add question'}</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
