import { PlusIcon, Trash2Icon } from 'lucide-react';
import { useFieldArray, useFormContext, useFormState, useWatch } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { FieldDescription, FieldError, FieldLegend, FieldSet } from '@/components/ui/field';

import { LANGUAGE_LABELS } from '../labels';
import { MAX_HIDDEN_TESTS, MAX_SAMPLE_TESTS, MAX_STARTER, MAX_TEST_TEXT } from '../limits';
import type { TestQuestionInput } from '../schema';
import { CODE_LANGUAGES } from '../types';

const CODE_CLASSNAME = 'max-h-80 font-mono text-[0.9375rem]';

type ChecksFieldProps = {
  name: 'code.sample_tests' | 'code.hidden_tests';
  title: string;
  description: string;
  max: number;
};

function ChecksField({ name, title, description, max }: ChecksFieldProps) {
  const { control, getFieldState } = useFormContext<TestQuestionInput>();
  const formState = useFormState<TestQuestionInput>({ name });
  const { error } = getFieldState(name, formState);
  const { fields, append, remove } = useFieldArray({ control, name });

  return (
    <FieldSet className="gap-3">
      <FieldLegend className="mb-0">{title}</FieldLegend>
      <FieldDescription>{description}</FieldDescription>
      {fields.map((field, index) => (
        <div key={field.id} className="flex flex-col gap-3 rounded-lg border p-4">
          <div className="flex min-h-9 items-center justify-between gap-3">
            <p className="font-bold">Check {index + 1}</p>
            {fields.length > 1 && (
              <Button type="button" variant="outline-destructive" size="sm" onClick={() => remove(index)}>
                <Trash2Icon aria-hidden />
                Remove<span className="sr-only"> check {index + 1}</span>
              </Button>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <TextAreaField<TestQuestionInput>
              name={`${name}.${index}.input`}
              label="What the program is given"
              rows={2}
              maxLength={MAX_TEST_TEXT}
              spellCheck={false}
              className={CODE_CLASSNAME}
            />
            <TextAreaField<TestQuestionInput>
              name={`${name}.${index}.output`}
              label="What it must print"
              rows={2}
              maxLength={MAX_TEST_TEXT}
              spellCheck={false}
              className={CODE_CLASSNAME}
            />
          </div>
        </div>
      ))}
      <FieldError errors={[error?.root ?? error]} />
      {fields.length < max && (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          onClick={() => append({ input: '', output: '' })}
        >
          <PlusIcon aria-hidden />
          Add a check
        </Button>
      )}
    </FieldSet>
  );
}

/** Languages, starting code and checks of a coding question. Use inside FormProvider. */
export function CodeFields() {
  const { register } = useFormContext<TestQuestionInput>();
  const { errors } = useFormState<TestQuestionInput>({ name: 'code' });
  const languages = useWatch<TestQuestionInput, 'code.languages'>({ name: 'code.languages' });

  return (
    <>
      <FieldSet className="gap-3">
        <FieldLegend className="mb-0">Languages people can use</FieldLegend>
        <div className="grid gap-2 sm:grid-cols-3">
          {CODE_LANGUAGES.map((language) => (
            <OptionCard
              key={language}
              value={language}
              aria-invalid={!!errors.code?.languages}
              {...register('code.languages')}
            >
              {LANGUAGE_LABELS[language]}
            </OptionCard>
          ))}
        </div>
        <FieldError errors={[errors.code?.languages?.root ?? errors.code?.languages]} />
      </FieldSet>

      {CODE_LANGUAGES.filter((language) => languages.includes(language)).map((language) => (
        <TextAreaField<TestQuestionInput>
          key={language}
          name={`code.starter.${language}`}
          label={`Starting code in ${LANGUAGE_LABELS[language]}`}
          isOptional
          description="People see this code first and continue from it."
          rows={4}
          maxLength={MAX_STARTER}
          spellCheck={false}
          className={CODE_CLASSNAME}
        />
      ))}

      <ChecksField
        name="code.sample_tests"
        title="Sample checks"
        description="Examples that candidates see with the question."
        max={MAX_SAMPLE_TESTS}
      />
      <ChecksField
        name="code.hidden_tests"
        title="Hidden checks"
        description="Used for marking. Candidates never see them."
        max={MAX_HIDDEN_TESTS}
      />
      {/* The backend can refuse the code as a whole. */}
      <FieldError errors={[errors.code?.root ?? (errors.code as { message?: string } | undefined)]} />
    </>
  );
}
