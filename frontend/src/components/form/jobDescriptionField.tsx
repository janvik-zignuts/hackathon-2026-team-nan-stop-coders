'use client';

import type { ComponentProps } from 'react';
import { useFormContext, useWatch, type FieldValues } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { countWords, MIN_DESCRIPTION_WORDS } from '@/lib/jobDescription';

type JobDescriptionFieldProps<T extends FieldValues> = Omit<
  ComponentProps<typeof TextAreaField<T>>,
  'description' | 'required' | 'isOptional'
>;

/** A job description with its word count. Use inside FormProvider. */
export function JobDescriptionField<T extends FieldValues>(props: JobDescriptionFieldProps<T>) {
  const { control } = useFormContext<T>();
  const text: string = useWatch({ control, name: props.name }) ?? '';
  const isFixed = props.readOnly || props.disabled;

  return (
    <TextAreaField<T>
      {...props}
      required
      description={
        isFixed
          ? undefined
          : `At least ${MIN_DESCRIPTION_WORDS} words. You have ${countWords(text)}. AI suggests skills from it.`
      }
    />
  );
}
