'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import Link from 'next/link';
import { useState } from 'react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Illustration } from '@/components/illustration';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { toOptions } from '@/components/selectBox';
import { SplitLayout } from '@/components/splitLayout';
import { Button } from '@/components/ui/button';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { interviewerDisplay } from '../interviewers';
import { toMinuteOptions } from '../minuteOptions';
import { MIN_QUESTION_LENGTH, questionFields, questionSchema, type QuestionInput } from '../schema';
import { INTERVIEWERS, type Interviewer } from '../types';

const LONG_QUESTION = 160;
const skillOptions = toOptions(['API design', 'Problem solving', 'Teamwork', 'Ownership']);
const minuteOptions = toMinuteOptions([3, 4, 5, 8]);

function getLengthHelp(length: number): string {
  if (length < MIN_QUESTION_LENGTH) return `Write at least ${MIN_QUESTION_LENGTH} letters.`;
  return length > LONG_QUESTION ? 'Long to hear aloud. Try to shorten it.' : 'Good length to hear aloud.';
}

type QuestionFormProps = {
  defaultValues: QuestionInput;
  onSubmit: (values: QuestionInput) => Promise<unknown>;
  /** Answers with another question for this interviewer. */
  onSuggest: (current: Pick<QuestionInput, 'text' | 'interviewer'>) => Promise<string>;
  isSuggesting: boolean;
};

export function QuestionForm({ defaultValues, onSubmit, onSuggest, isSuggesting }: QuestionFormProps) {
  const form = useForm<QuestionInput>({ resolver: zodResolver(questionSchema), defaultValues });
  const [text, interviewer] = useWatch({ control: form.control, name: ['text', 'interviewer'] });
  const [suggested, setSuggested] = useState('');
  const [isSaved, setIsSaved] = useState(false);
  const { isDirty, errors } = form.formState;
  const length = text.trim().length;
  const { name, illustration } = interviewerDisplay[interviewer];

  const submit = async (values: QuestionInput) => {
    try {
      await onSubmit(values);
      // The saved values are the new starting point, so the next change counts as unsaved.
      form.reset(values);
      setIsSaved(true);
    } catch (error) {
      applyServerErrors(error, questionFields, form.setError);
    }
  };

  const suggest = async () => {
    try {
      const next = await onSuggest(form.getValues());
      form.setValue('text', next, { shouldDirty: true, shouldValidate: true });
      setSuggested(`New question: ${next}`);
    } catch (error) {
      applyServerErrors(error, questionFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <SplitLayout>
            <div className="flex min-w-0 flex-col gap-6">
              <section className="flex flex-col gap-4">
                <TextAreaField<QuestionInput>
                  name="text"
                  label="Question"
                  rows={3}
                  description={errors.text ? undefined : getLengthHelp(length)}
                />
                <Button
                  type="button"
                  variant="outline"
                  className="self-start"
                  disabled={isSuggesting}
                  aria-busy={isSuggesting}
                  onClick={() => void suggest()}
                >
                  Suggest another with AI
                </Button>
                <p role="status" className="sr-only">
                  {suggested}
                </p>
              </section>
              <fieldset className="min-w-0">
                <legend className="mb-2">
                  <h2>Who asks it?</h2>
                </legend>
                <div className="flex flex-col gap-2">
                  {INTERVIEWERS.map((code) => (
                    <OptionCard key={code} type="radio" value={code} {...form.register('interviewer')}>
                      <InterviewerLabel interviewer={code} />
                    </OptionCard>
                  ))}
                </div>
              </fieldset>
              <section className="grid grid-cols-[repeat(auto-fit,minmax(min(12.5rem,100%),1fr))] gap-4">
                <SelectField<QuestionInput> name="skill" label="Skill it checks" options={skillOptions} />
                <SelectField<QuestionInput> name="minutes" label="Time to answer" options={minuteOptions} />
              </section>
              <section className="flex flex-col gap-4">
                <TextAreaField<QuestionInput>
                  name="goodAnswer"
                  label="What a good answer includes"
                  rows={3}
                  description="The AI scores against this. Candidates never see it."
                />
                <TextAreaField<QuestionInput> name="hint" label="Hint, if the candidate asks" rows={2} />
              </section>
              <FormError />
              <div className="flex flex-wrap gap-3">
                <SubmitButton pendingLabel="Saving…">Save question</SubmitButton>
                <Button variant="outline" nativeButton={false} render={<Link href="/templates" />}>
                  Cancel
                </Button>
              </div>
              <p role="status">{isSaved && !isDirty && 'Question saved.'}</p>
            </div>
            <aside>
              <Panel tone="mint" aria-label="Preview" className="items-center text-center">
                <p className="font-bold">What the candidate sees</p>
                <Illustration name={illustration} size={136} />
                <p className="font-bold">{name}</p>
                <h2 className="max-w-full break-words">{text.trim() || 'Your question'}</h2>
              </Panel>
            </aside>
          </SplitLayout>
        </FormFields>
      </form>
    </FormProvider>
  );
}

function InterviewerLabel({ interviewer }: { interviewer: Interviewer }) {
  const { name, role, illustration } = interviewerDisplay[interviewer];
  return (
    <span className="flex items-center gap-3">
      <Illustration name={illustration} size={48} />
      <span>
        {name}
        <span className="block font-normal text-muted-foreground">{role}</span>
      </span>
    </span>
  );
}
