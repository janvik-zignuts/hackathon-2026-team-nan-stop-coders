'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlusIcon, Trash2Icon } from 'lucide-react';
import { FormProvider, useFieldArray, useForm, useFormState, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { notify } from '@/lib/notify';

import { useAddTestQuestion } from '../../api/hooks/useAddTestQuestion';
import { useUpdateTestQuestion } from '../../api/hooks/useUpdateTestQuestion';
import { questionTypeLabels } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { testQuestionSchema, type TestQuestionFormInput } from '../../schema';
import type { Skill, TestQuestion } from '../../types';
import { useUnsavedChanges } from './unsavedChanges';

const TYPES = (['choice', 'written', 'case'] as const).map((value) => ({ value, label: questionTypeLabels[value] }));

/** With `question`, changes that one. A code question cannot be written here. */
export function TestQuestionForm({ campaignId, skills, question, onDone }: FormProps) {
  const form = useForm<TestQuestionFormInput>({
    resolver: zodResolver(testQuestionSchema),
    mode: 'all',
    defaultValues: {
      type: question && question.type !== 'code' ? question.type : 'choice',
      skillId: question?.skill_id ?? (skills.length === 1 ? skills[0].id : ''),
      body: question?.body ?? '',
      marks: String(question?.marks ?? 1),
      options: question?.options.length ? question.options.map((text) => ({ text })) : [{ text: '' }, { text: '' }],
      correct: String(question?.correct_option ?? ''),
      expected: question?.expected_points.join('\n') ?? '',
    },
  });
  const options = useFieldArray({ control: form.control, name: 'options' });
  const type = useWatch({ control: form.control, name: 'type' });
  const add = useAddTestQuestion(campaignId);
  const update = useUpdateTestQuestion(question?.id ?? '');
  useUnsavedChanges(form.formState.isDirty, () => [
    question ? 'the test question you changed' : 'the new test question',
  ]);

  const submit = async (input: TestQuestionFormInput) => {
    const expected = input.expected
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean);
    try {
      const content = {
        type: input.type,
        body: input.body,
        marks: Number(input.marks),
        skill_id: input.skillId,
        ...(input.type === 'choice'
          ? { options: input.options.map((option) => option.text), correct_option: Number(input.correct) }
          : { expected_points: expected }),
      };
      if (question) {
        // Another type leaves nothing of the old one behind.
        const cleared = input.type === 'choice' ? { expected_points: [] } : { options: [], correct_option: null };
        await update.mutateAsync({ ...cleared, ...content });
      } else await add.mutateAsync(content);
      notify.success(question ? 'Question changed.' : 'Question added.');
      onDone();
    } catch (error) {
      applyApiErrors(
        error,
        { body: 'body', marks: 'marks', skill_id: 'skillId', options: 'correct', correct_option: 'correct' },
        form.setError,
      );
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)} className="rounded-lg border p-4">
        <FormFields>
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-[repeat(auto-fit,minmax(min(12rem,100%),1fr))] items-start gap-4">
              <SelectField<TestQuestionFormInput> name="type" label="Type" options={TYPES} required />
              <SelectField<TestQuestionFormInput>
                name="skillId"
                label="Skill"
                required
                options={skills.map((skill) => ({ value: skill.id, label: skill.name }))}
              />
              <TextField<TestQuestionFormInput> name="marks" inputMode="numeric" label="Marks" required />
            </div>
            <TextAreaField<TestQuestionFormInput> name="body" label="Question" rows={3} required />
            {type === 'choice' ? (
              <fieldset className="flex min-w-0 flex-col gap-3">
                <legend className="mb-2 font-bold">Answers. Mark the right one.</legend>
                {options.fields.map((option, index) => (
                  <div key={option.id} className="flex items-start gap-3">
                    <input
                      type="radio"
                      value={String(index)}
                      aria-label={`Answer ${index + 1} is right`}
                      className="mt-10 size-6 shrink-0 accent-primary"
                      {...form.register('correct')}
                    />
                    <div className="min-w-0 flex-1">
                      <TextField<TestQuestionFormInput>
                        name={`options.${index}.text`}
                        label={`Answer ${index + 1}`}
                        required
                      />
                    </div>
                    {options.fields.length > 2 && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="mt-7"
                        onClick={() => {
                          options.remove(index);
                          // The answers below move up, so the mark would point at another one.
                          form.setValue('correct', '');
                        }}
                      >
                        <Trash2Icon aria-hidden />
                        <span className="sr-only">Remove answer {index + 1}</span>
                      </Button>
                    )}
                  </div>
                ))}
                <CorrectError />
                <Button
                  type="button"
                  variant="ghost"
                  className="self-start"
                  disabled={options.fields.length >= 6}
                  onClick={() => options.append({ text: '' })}
                >
                  <PlusIcon aria-hidden />
                  Add an answer
                </Button>
              </fieldset>
            ) : (
              <TextAreaField<TestQuestionFormInput>
                name="expected"
                label="Points a good answer has"
                isOptional
                description="One on each line."
                rows={4}
              />
            )}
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

type FormProps = { campaignId: string; skills: Skill[]; question?: TestQuestion; onDone: () => void };

function CorrectError() {
  const { errors } = useFormState<TestQuestionFormInput>();
  return <FieldError errors={[errors.correct]} />;
}
