'use client';

import { PlusIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';
import { useController, useFieldArray, useFormContext, useFormState, useWatch } from 'react-hook-form';

import { CodeEditor } from '@/components/codeEditor';
import { EDITOR_CONTROL } from '@/components/editorButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { SelectBox } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { FieldDescription, FieldError, FieldLegend, FieldSet } from '@/components/ui/field';
import { CODE_LANGUAGES, languageNames, type CodeLanguage } from '@/lib/codeLanguages';
import { cn } from '@/lib/utils';

import {
  MAX_CODE_PROBLEMS,
  MAX_HIDDEN_TESTS,
  MAX_PROBLEM_TEXT,
  MAX_PROBLEM_TITLE,
  MAX_SAMPLE_TESTS,
  MAX_STARTER,
  MAX_TEST_TEXT,
  newCodeProblem,
  type WorkTaskInput,
} from '../../schema';

/** The programs that people write in a work task with code. Inside the form of the task. */
export function CodeProblems({ isReadOnly }: { isReadOnly: boolean }) {
  const { control, getValues, setValue } = useFormContext<WorkTaskInput>();
  const { fields, append, remove } = useFieldArray({ control, name: 'code_tasks' });

  const removeProblem = (index: number) => {
    remove(index);
    // The scoring guide names a problem by its number, which changes for the ones after it.
    getValues('criteria').forEach(({ problem }, line) => {
      if (problem === null || problem <= index) return;
      setValue(`criteria.${line}.problem`, problem === index + 1 ? null : problem - 1, { shouldDirty: true });
    });
  };

  return (
    <section aria-label="Coding problems" className="flex flex-col gap-3">
      <div>
        <h4 className="font-bold">Coding problems</h4>
        <p className="text-muted-foreground">
          {fields.length
            ? 'People write each program in the code editor and run it there.'
            : 'Without a problem here, the text above says what to write. People choose the language, and AI suggests every mark.'}
        </p>
      </div>
      {fields.map((field, index) => (
        <Problem
          key={field.id}
          index={index}
          isReadOnly={isReadOnly}
          onRemove={isReadOnly ? undefined : () => removeProblem(index)}
        />
      ))}
      {!isReadOnly && fields.length < MAX_CODE_PROBLEMS && (
        <Button type="button" variant="outline" className="self-start" onClick={() => append(newCodeProblem())}>
          <PlusIcon aria-hidden />
          Add a coding problem
        </Button>
      )}
    </section>
  );
}

type ProblemProps = { index: number; isReadOnly: boolean; onRemove?: () => void };

function Problem({ index, isReadOnly, onRemove }: ProblemProps) {
  const { register } = useFormContext<WorkTaskInput>();
  const { errors } = useFormState<WorkTaskInput>({ name: `code_tasks.${index}.languages` });
  const languageError = errors.code_tasks?.[index]?.languages;
  const number = index + 1;

  return (
    <div role="group" aria-label={`Problem ${number}`} className="flex min-w-0 flex-col gap-5 rounded-lg border p-4">
      <div className="flex min-h-11 flex-wrap items-center justify-between gap-3">
        <h5 className="font-bold">Problem {number}</h5>
        {onRemove && (
          <Button type="button" variant="ghost" className="text-destructive hover:text-destructive" onClick={onRemove}>
            <Trash2Icon aria-hidden />
            Remove<span className="sr-only"> problem {number}</span>
          </Button>
        )}
      </div>
      <fieldset disabled={isReadOnly} className="flex min-w-0 flex-col gap-5">
        <TextField<WorkTaskInput>
          name={`code_tasks.${index}.title`}
          label="Short name (optional)"
          autoComplete="off"
          maxLength={MAX_PROBLEM_TITLE}
        />
        <TextAreaField<WorkTaskInput>
          name={`code_tasks.${index}.description`}
          label="What to write"
          description="Say what the program is given and what it must print. With only one problem, the text above can say it too."
          rows={4}
          maxLength={MAX_PROBLEM_TEXT}
        />
        <FieldSet className="gap-3">
          <FieldLegend className="mb-0">Languages people can use</FieldLegend>
          <div className="grid gap-2 sm:grid-cols-2">
            {CODE_LANGUAGES.map((language) => (
              <OptionCard
                key={language}
                value={language}
                aria-invalid={!!languageError}
                {...register(`code_tasks.${index}.languages`)}
              >
                {languageNames[language]}
              </OptionCard>
            ))}
          </div>
          <FieldError errors={[languageError?.root ?? (languageError as { message?: string } | undefined)]} />
        </FieldSet>
      </fieldset>
      {/* Outside the locked fields, so that the code of every language can still be read. */}
      <StarterCode index={index} isReadOnly={isReadOnly} />
      <fieldset disabled={isReadOnly} className="flex min-w-0 flex-col gap-5">
        <Tests
          index={index}
          list="sample_tests"
          title="Examples"
          description="People see these and can run their code with them."
          max={MAX_SAMPLE_TESTS}
          isReadOnly={isReadOnly}
        />
        <Tests
          index={index}
          list="hidden_tests"
          title="Hidden tests"
          description="They run after submitting and can give marks. People never see them."
          max={MAX_HIDDEN_TESTS}
          isReadOnly={isReadOnly}
        />
      </fieldset>
    </div>
  );
}

function StarterCode({ index, isReadOnly }: { index: number; isReadOnly: boolean }) {
  const languages = useWatch<WorkTaskInput, `code_tasks.${number}.languages`>({
    name: `code_tasks.${index}.languages`,
  });
  const [chosen, setChosen] = useState<CodeLanguage | null>(null);
  const offered = CODE_LANGUAGES.filter((language) => languages.includes(language));
  const language = offered.find((item) => item === chosen) ?? offered[0];
  if (!language) return null;

  return (
    <div className="flex min-w-0 flex-col gap-2">
      <p className="font-bold">
        Starting code <span className="font-normal text-muted-foreground">(optional)</span>
      </p>
      <StarterEditor
        // Another language is another text, with its own "undo".
        key={language}
        index={index}
        language={language}
        offered={offered}
        isReadOnly={isReadOnly}
        onLanguageChange={(next) => setChosen(offered.find((item) => item === next) ?? null)}
      />
      <p className="text-muted-foreground">
        People continue from this code. It reads from standard input and prints the answer.
        {language === 'java' && ' The class is called Main.'}
      </p>
    </div>
  );
}

type StarterEditorProps = {
  index: number;
  language: CodeLanguage;
  offered: readonly CodeLanguage[];
  isReadOnly: boolean;
  onLanguageChange: (language: string) => void;
};

function StarterEditor({ index, language, offered, isReadOnly, onLanguageChange }: StarterEditorProps) {
  const { control } = useFormContext<WorkTaskInput>();
  const { field, fieldState } = useController({ control, name: `code_tasks.${index}.starter.${language}` });

  return (
    <>
      <CodeEditor
        label={`Starting code of problem ${index + 1}, ${languageNames[language]}`}
        syntax={language}
        value={field.value}
        maxLength={MAX_STARTER}
        isReadOnly={isReadOnly}
        onChange={field.onChange}
        toolbar={
          <SelectBox
            aria-label="Language of the starting code"
            options={offered.map((item) => ({ value: item, label: languageNames[item] }))}
            value={language}
            onValueChange={onLanguageChange}
            className={cn(EDITOR_CONTROL, 'w-40 data-[size=default]:h-10 [&_svg]:text-primary-foreground')}
          />
        }
      />
      <FieldError errors={[fieldState.error]} />
    </>
  );
}

type TestsProps = {
  index: number;
  list: 'sample_tests' | 'hidden_tests';
  title: string;
  description: string;
  max: number;
  isReadOnly: boolean;
};

const CODE_CLASSNAME = 'max-h-80 font-mono text-[0.9375rem]';

function Tests({ index, list, title, description, max, isReadOnly }: TestsProps) {
  const { control } = useFormContext<WorkTaskInput>();
  const name = `code_tasks.${index}.${list}` as const;
  const { fields, append, remove } = useFieldArray({ control, name });
  const word = list === 'sample_tests' ? 'Example' : 'Test';

  return (
    <FieldSet className="gap-3">
      <FieldLegend className="mb-0">{title}</FieldLegend>
      <FieldDescription>{description}</FieldDescription>
      {fields.map((field, row) => (
        <div key={field.id} className="flex flex-col gap-3 rounded-lg border p-4">
          <div className="flex min-h-9 items-center justify-between gap-3">
            <p className="font-bold">
              {word} {row + 1}
            </p>
            {!isReadOnly && (
              <Button type="button" variant="outline-destructive" size="sm" onClick={() => remove(row)}>
                <Trash2Icon aria-hidden />
                Remove
                <span className="sr-only">
                  {' '}
                  {word.toLowerCase()} {row + 1}
                </span>
              </Button>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <TextAreaField<WorkTaskInput>
              name={`${name}.${row}.input`}
              label="What the program is given"
              rows={2}
              maxLength={MAX_TEST_TEXT}
              spellCheck={false}
              className={CODE_CLASSNAME}
            />
            <TextAreaField<WorkTaskInput>
              name={`${name}.${row}.output`}
              label="What it must print"
              rows={2}
              maxLength={MAX_TEST_TEXT}
              spellCheck={false}
              className={CODE_CLASSNAME}
            />
          </div>
        </div>
      ))}
      {!isReadOnly && fields.length < max && (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          onClick={() => append({ input: '', output: '' })}
        >
          <PlusIcon aria-hidden />
          Add {list === 'sample_tests' ? 'an example' : 'a hidden test'}
        </Button>
      )}
    </FieldSet>
  );
}
