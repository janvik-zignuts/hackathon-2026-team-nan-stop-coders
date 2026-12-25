import { PlusIcon, XIcon } from 'lucide-react';
import { useId } from 'react';
import { useFieldArray, useFormContext, useFormState, useWatch } from 'react-hook-form';

import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { FieldDescription, FieldError, FieldLegend, FieldSet } from '@/components/ui/field';

import { MAX_OPTIONS, MAX_SHORT_TEXT, MIN_OPTIONS } from '../limits';
import type { TestQuestionInput } from '../schema';

/** The options of a multiple choice question, with the correct one selected. Use inside FormProvider. */
export function ChoiceFields() {
  const id = useId();
  const { control, getFieldState, getValues, setValue, trigger } = useFormContext<TestQuestionInput>();
  const formState = useFormState<TestQuestionInput>({ name: 'options' });
  const { error } = getFieldState('options', formState);
  const { fields, append, remove } = useFieldArray({ control, name: 'options' });
  const options = useWatch<TestQuestionInput, 'options'>({ name: 'options' });

  // One option's error can depend on another, such as two that say the same.
  const checkAgain = () => {
    if (error) void trigger('options');
  };

  const setCorrect = (correct: number) => {
    getValues('options').forEach((_, index) =>
      setValue(`options.${index}.isCorrect`, index === correct, { shouldDirty: true }),
    );
    checkAgain();
  };

  return (
    <FieldSet className="gap-3" onBlur={checkAgain}>
      <FieldLegend className="mb-0">Options</FieldLegend>
      <FieldDescription>
        Select the circle beside the correct answer. Candidates do not see which one it is.
      </FieldDescription>
      {fields.map((field, index) => (
        <div key={field.id} className="flex items-start gap-1">
          <label className="flex size-12 shrink-0 cursor-pointer items-center justify-center">
            <input
              type="radio"
              name={id}
              checked={options[index]?.isCorrect ?? false}
              onChange={() => setCorrect(index)}
              className="size-6 accent-primary"
            />
            <span className="sr-only">Option {index + 1} is the correct answer</span>
          </label>
          <TextField<TestQuestionInput>
            name={`options.${index}.text`}
            label={`Option ${index + 1}`}
            hideLabel
            placeholder={`Option ${index + 1}`}
            autoComplete="off"
            maxLength={MAX_SHORT_TEXT}
            containerClassName="min-w-0 flex-1"
          />
          {fields.length > MIN_OPTIONS && (
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={`Remove option ${index + 1}`}
              onClick={() => remove(index)}
            >
              <XIcon aria-hidden />
            </Button>
          )}
        </div>
      ))}
      <FieldError errors={[error?.root ?? error]} />
      {fields.length < MAX_OPTIONS && (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          onClick={() => append({ text: '', isCorrect: false })}
        >
          <PlusIcon aria-hidden />
          Add an option
        </Button>
      )}
    </FieldSet>
  );
}
