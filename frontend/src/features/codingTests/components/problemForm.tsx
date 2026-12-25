'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlayIcon, PlusIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { FormProvider, useFieldArray, useForm, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { toOptions } from '@/components/selectBox';
import { SplitLayout } from '@/components/splitLayout';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { levelDisplay } from '../problemLevels';
import { problemFields, problemSchema, type ProblemInput } from '../schema';
import { PROBLEM_LEVELS } from '../types';
import { ChecksTable, type RunState } from './checksTable';
import { CodeViewer } from './codeViewer';

const levelOptions = PROBLEM_LEVELS.map((level) => ({ value: level, label: levelDisplay[level].label }));
const topicOptions = toOptions([
  'Arrays',
  'Design',
  'Dynamic programming',
  'Graphs',
  'Hash maps',
  'Maths',
  'Sorting',
  'Stacks',
  'Strings',
]);
const minuteOptions = [10, 15, 20, 25, 30].map((value) => ({ value: String(value), label: `${value} min` }));

type ProblemFormProps = {
  defaultValues: ProblemInput;
  isNew: boolean;
  inputName: string;
  inputHint: string;
  /** One message for each check, or null when the model answer matches. */
  onRunChecks: (values: Pick<ProblemInput, 'checks' | 'modelAnswer'>) => Promise<(string | null)[]>;
  isRunning: boolean;
  onSubmit: (values: ProblemInput) => Promise<unknown>;
};

export function ProblemForm({
  defaultValues,
  isNew,
  inputName,
  inputHint,
  onRunChecks,
  isRunning,
  onSubmit,
}: ProblemFormProps) {
  const form = useForm<ProblemInput>({ resolver: zodResolver(problemSchema), defaultValues });
  const checks = useFieldArray({ control: form.control, name: 'checks' });
  const [name, statement, watchedChecks] = useWatch({
    control: form.control,
    name: ['name', 'statement', 'checks'],
  });
  // A saved problem passed all its checks, because it cannot be saved otherwise.
  const [run, setRun] = useState<RunState>(isNew ? { status: 'notRun' } : { status: 'ran', failures: {} });
  const [isSaved, setIsSaved] = useState(false);
  const { isSubmitting, isDirty, errors } = form.formState;

  const total = checks.fields.length;
  const failed = run.status === 'ran' ? checks.fields.filter(({ id }) => run.failures[id]).length : total;
  const isReady = run.status === 'ran' && failed === 0;
  const example = watchedChecks.find(({ isVisible }) => isVisible);

  let runSummary = `The model answer passes ${total - failed} of ${total} checks. Fix the ones in red.`;
  if (isReady) runSummary = `The model answer passes all ${total} checks.`;
  else if (run.status === 'notRun') {
    runSummary = isNew ? 'Run the model answer before you save.' : 'You changed a check. Run the model answer again.';
  }

  const markChanged = () => setRun({ status: 'notRun' });

  const runChecks = async () => {
    form.clearErrors('root.server');
    const rowIds = checks.fields.map(({ id }) => id);
    try {
      const messages = await onRunChecks(form.getValues());
      setRun({
        status: 'ran',
        failures: Object.fromEntries(
          rowIds.flatMap((id, index) => {
            const message = messages[index];
            return message ? [[id, message]] : [];
          }),
        ),
      });
    } catch (error) {
      applyServerErrors(error, problemFields, form.setError);
    }
  };

  const submit = async (values: ProblemInput) => {
    try {
      await onSubmit(values);
      form.reset(values);
      // Resetting gives the rows new IDs. Every check has just passed, so none is failing.
      setRun({ status: 'ran', failures: {} });
      setIsSaved(true);
    } catch (error) {
      applyServerErrors(error, problemFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex min-w-0 flex-col gap-8">
            <SplitLayout>
              <section aria-label="Problem" className="flex min-w-0 flex-col gap-4">
                <TextField<ProblemInput> name="name" label="Problem name" autoComplete="off" />
                <TextAreaField<ProblemInput> name="statement" label="What the candidate reads" rows={4} />
                <div className="grid grid-cols-[repeat(auto-fit,minmax(min(10.625rem,100%),1fr))] gap-4">
                  <SelectField<ProblemInput> name="level" label="Level" options={levelOptions} />
                  <SelectField<ProblemInput> name="topic" label="Topic" options={topicOptions} />
                  <SelectField<ProblemInput> name="minutes" label="Expected time" options={minuteOptions} />
                </div>
              </section>
              <Panel as="aside" tone="mint" aria-label="Preview">
                <p className="font-bold">What the candidate sees</p>
                <h2 className="break-words">{name.trim() || 'Problem name'}</h2>
                {statement.trim() && <p className="break-words whitespace-pre-line">{statement}</p>}
                <div className="flex flex-col gap-1">
                  <strong>Example</strong>
                  {example ? (
                    <p>
                      For <code className="font-mono text-[0.9375rem] break-all">{example.input}</code>, return{' '}
                      <code className="font-mono text-[0.9375rem] break-all">{example.expected}</code>
                    </p>
                  ) : (
                    <p>No example yet. Set one check to Shown.</p>
                  )}
                </div>
              </Panel>
            </SplitLayout>

            <section aria-labelledby="checks-title" className="flex min-w-0 flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
                <div className="min-w-0 flex-[1_1_15rem]">
                  <h2 id="checks-title">Checks</h2>
                  <p className="text-muted-foreground">
                    {inputHint} Hidden checks run only when the candidate submits.
                  </p>
                </div>
                <div className="flex flex-wrap gap-3">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      const last = form.getValues('checks').at(-1);
                      checks.append({
                        input: last?.input ?? '',
                        expected: last?.expected ?? '',
                        isVisible: false,
                      });
                      markChanged();
                    }}
                  >
                    <PlusIcon aria-hidden />
                    Add a check
                  </Button>
                  <Button type="button" disabled={isRunning} aria-busy={isRunning} onClick={() => void runChecks()}>
                    <PlayIcon aria-hidden />
                    Run the model answer
                  </Button>
                </div>
              </div>
              <p role="status" className="font-bold">
                {isRunning ? 'Running the model answer…' : runSummary}
              </p>
              <ChecksTable
                rows={checks.fields}
                inputName={inputName}
                run={run}
                onEdit={markChanged}
                onRemove={checks.remove}
              />
              {errors.checks && <FieldError>Fill in the input and the answer of every check.</FieldError>}
            </section>

            <section aria-labelledby="answer-title" className="flex min-w-0 flex-col gap-4">
              <h2 id="answer-title">Model answer</h2>
              <p className="text-muted-foreground">Candidates never see it. It proves that your checks are right.</p>
              {isNew ? (
                <TextAreaField<ProblemInput>
                  name="modelAnswer"
                  label="Code, in JavaScript"
                  rows={8}
                  spellCheck={false}
                  className="font-mono text-[0.9375rem]"
                  onInput={markChanged}
                />
              ) : (
                <CodeViewer label="Model answer" language="JavaScript" code={defaultValues.modelAnswer} />
              )}
            </section>

            <FormError />
            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" disabled={!isReady || isRunning || isSubmitting} aria-busy={isSubmitting}>
                Save problem
              </Button>
              <Button variant="outline" nativeButton={false} render={<Link href="/templates/coding" />}>
                Cancel
              </Button>
              <p role="status">{isSaved && !isDirty && 'Problem saved.'}</p>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
