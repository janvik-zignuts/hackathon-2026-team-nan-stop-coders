'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, useFormContext, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { FieldGroup, FieldLegend, FieldSet } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useAddTestQuestion } from '../api/hooks/useAddTestQuestion';
import { useUpdateTestQuestion } from '../api/hooks/useUpdateTestQuestion';
import { TYPE_DISPLAY } from '../labels';
import { MAX_BODY, MAX_MARKS } from '../limits';
import {
  getTestQuestionChanges,
  testQuestionFields,
  testQuestionSchema,
  toTestQuestionBody,
  toTestQuestionInput,
  type TestQuestionInput,
} from '../schema';
import { QUESTION_TYPES, type JobSkill, type TestQuestion } from '../types';
import { ChoiceFields } from './choiceFields';
import { CodeFields } from './codeFields';
import { PointsField } from './pointsField';

/** The fields that belong to the chosen kind of question. */
function TypeFields() {
  const type = useWatch<TestQuestionInput, 'type'>({ name: 'type' });
  if (type === 'choice') return <ChoiceFields />;
  return (
    <>
      {type === 'code' && <CodeFields />}
      <PointsField />
    </>
  );
}

function TypeField() {
  const { register } = useFormContext<TestQuestionInput>();
  return (
    <FieldSet className="gap-3">
      <FieldLegend className="mb-0">Kind of question</FieldLegend>
      <div className="grid gap-2 sm:grid-cols-2">
        {QUESTION_TYPES.map((type) => (
          <OptionCard
            key={type}
            type="radio"
            value={type}
            description={TYPE_DISPLAY[type].description}
            {...register('type')}
          >
            {TYPE_DISPLAY[type].label}
          </OptionCard>
        ))}
      </div>
    </FieldSet>
  );
}

type TestQuestionFormProps = {
  campaignId: string;
  /** The round that a new question goes to. */
  stepId: string | undefined;
  /** Null writes a new one. */
  question: TestQuestion | null;
  skills: readonly JobSkill[];
  onSaved: () => void;
};

/** Writes a test question, or edits one. Saving a draft approves it. */
export function TestQuestionForm({ campaignId, stepId, question, skills, onSaved }: TestQuestionFormProps) {
  const addQuestion = useAddTestQuestion(campaignId);
  const updateQuestion = useUpdateTestQuestion(campaignId);
  const isDraft = question?.approved_at === null;
  const form = useForm<TestQuestionInput>({
    resolver: zodResolver(testQuestionSchema),
    mode: 'all',
    defaultValues: toTestQuestionInput(question),
  });

  const onSubmit = async (values: TestQuestionInput) => {
    const body = toTestQuestionBody(values);
    try {
      if (question) {
        const changes = getTestQuestionChanges(body, toTestQuestionBody(toTestQuestionInput(question)));
        // An unchanged draft is still sent: saving is what approves it.
        if (isDraft || Object.keys(changes).length)
          await updateQuestion.mutateAsync({ id: question.id, body: changes });
      } else {
        await addQuestion.mutateAsync({ ...body, step_id: stepId });
      }
      onSaved();
    } catch (error) {
      applyServerErrors(error, testQuestionFields, form.setError);
      // The form marks the correct answer inside the options, so it has no field of that name.
      const message = error instanceof ApiError ? error.fieldErrors.correct_option : undefined;
      if (message) form.setError('options', { type: 'server', message });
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
            <TypeField />
            <TextAreaField<TestQuestionInput> name="body" label="Question" rows={4} maxLength={MAX_BODY} required />
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField<TestQuestionInput>
                name="skill_id"
                label="Skill it checks"
                placeholder="Choose a skill"
                options={skills.map(({ id, name }) => ({ value: id, label: name }))}
              />
              <TextField<TestQuestionInput>
                name="marks"
                label="Marks"
                description={`From 1 to ${MAX_MARKS}. More marks make it count more in the test.`}
                type="number"
                inputMode="numeric"
                min={1}
                max={MAX_MARKS}
                required
              />
            </div>
            <TypeFields />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">
                {!question ? 'Add question' : isDraft ? 'Save and approve' : 'Save changes'}
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
