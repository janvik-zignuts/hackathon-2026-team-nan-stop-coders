'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState, type ReactNode } from 'react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { TextField } from '@/components/form/textField';
import { KeyValueList } from '@/components/keyValueList';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { SplitLayout } from '@/components/splitLayout';
import { Button } from '@/components/ui/button';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { codingTestFields, codingTestSchema, type CodingTestInput } from '../schema';
import type { ProblemSummary } from '../types';

const LANGUAGES = ['JavaScript', 'Python', 'Java'];
const limitOptions = [30, 45, 60, 90].map((minutes) => ({ value: String(minutes), label: `${minutes} min` }));
const linkOptions = [3, 5, 7].map((days) => ({ value: String(days), label: `${days} days` }));
/** Free minutes that fit one more problem. */
const ROOM_FOR_ANOTHER = 15;

function getAdvice(planned: number, limit: number): string {
  if (planned > limit) return 'Too much for the time. Remove a problem or give more time.';
  if (limit - planned >= ROOM_FOR_ANOTHER) return 'There is room for one more problem.';
  return 'A good fit for the time limit.';
}

type CodingTestFormProps = {
  defaultValues: CodingTestInput;
  /** The chosen problems, for the planned time. */
  problems: ProblemSummary[];
  onSubmit: (values: CodingTestInput) => Promise<unknown>;
  /** Between the first fields and the languages: the problems in order. */
  children: ReactNode;
  /** Under the save panel. */
  aside: ReactNode;
};

export function CodingTestForm({ defaultValues, problems, onSubmit, children, aside }: CodingTestFormProps) {
  const form = useForm<CodingTestInput>({ resolver: zodResolver(codingTestSchema), defaultValues });
  const [limitMinutes, languages] = useWatch({ control: form.control, name: ['limitMinutes', 'languages'] });
  const [isSaved, setIsSaved] = useState(false);
  const { isSubmitting, isDirty } = form.formState;

  const planned = problems.reduce((sum, { minutes }) => sum + minutes, 0);
  const limit = Number(limitMinutes);
  const hasLanguage = languages.length > 0;

  const submit = async (values: CodingTestInput) => {
    try {
      await onSubmit(values);
      form.reset(values);
      setIsSaved(true);
    } catch (error) {
      applyServerErrors(error, codingTestFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <SplitLayout>
        <form method="post" noValidate id="coding-test" onSubmit={form.handleSubmit(submit)}>
          <FormFields>
            <div className="flex flex-col gap-8">
              <section className="flex flex-col gap-4">
                <TextField<CodingTestInput> name="name" label="Test name" autoComplete="off" />
                <div className="grid grid-cols-[repeat(auto-fit,minmax(min(12.5rem,100%),1fr))] gap-4">
                  <SelectField<CodingTestInput> name="limitMinutes" label="Time limit" options={limitOptions} />
                  <SelectField<CodingTestInput> name="linkDays" label="Link works for" options={linkOptions} />
                </div>
              </section>
              {children}
              <fieldset className="flex min-w-0 flex-col gap-4">
                <legend className="mb-3">
                  <h2>Languages candidates can use</h2>
                </legend>
                <div className="grid grid-cols-[repeat(auto-fit,minmax(min(10.625rem,100%),1fr))] gap-3">
                  {LANGUAGES.map((language) => (
                    <OptionCard key={language} value={language} {...form.register('languages')}>
                      {language}
                    </OptionCard>
                  ))}
                </div>
                {!hasLanguage && (
                  <p role="alert" className="font-bold text-destructive">
                    Choose at least one language.
                  </p>
                )}
              </fieldset>
              <fieldset className="flex min-w-0 flex-col gap-2">
                <legend className="mb-3">
                  <h2>During the test</h2>
                </legend>
                <OptionCard
                  description="They do not have to give a reason. You see that they used it."
                  {...form.register('allowsExtraTime')}
                >
                  Let candidates ask for 50% more time
                </OptionCard>
                <OptionCard
                  description="Kabir gives it. Hints show beside the code when you read it."
                  {...form.register('allowsHints')}
                >
                  Allow one hint per problem
                </OptionCard>
              </fieldset>
            </div>
          </FormFields>
        </form>
        <aside className="flex min-w-0 flex-col gap-4">
          <Panel tone={planned > limit ? 'sun' : 'mint'}>
            <h2>
              {planned} of {limit} min planned
            </h2>
            <ProgressBar value={(planned / limit) * 100} label="Planned time" />
            <p role="status">{getAdvice(planned, limit)}</p>
            <KeyValueList
              items={[
                { label: 'Problems', value: problems.length },
                { label: 'Checks', value: problems.reduce((sum, { checkCount }) => sum + checkCount, 0) },
              ]}
            />
            <FormError />
            <Button
              type="submit"
              form="coding-test"
              className="w-full"
              disabled={!hasLanguage || isSubmitting}
              aria-busy={isSubmitting}
            >
              Save test
            </Button>
            <p role="status" className="empty:hidden">
              {isSaved && !isDirty && 'Test saved. You can send it now.'}
            </p>
          </Panel>
          {aside}
        </aside>
      </SplitLayout>
    </FormProvider>
  );
}
