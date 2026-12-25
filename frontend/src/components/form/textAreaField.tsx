'use client';

import { useId, type ComponentProps, type ReactNode } from 'react';
import { useFormContext, useFormState, type FieldValues, type Path } from 'react-hook-form';

import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Textarea } from '@/components/ui/textarea';

type TextAreaFieldProps<T extends FieldValues> = Omit<ComponentProps<typeof Textarea>, 'name' | 'id'> & {
  name: Path<T>;
  label: string;
  description?: ReactNode;
  /** Adds "(optional)" to the label. */
  isOptional?: boolean;
};

/** Use inside FormProvider. */
export function TextAreaField<T extends FieldValues>({
  name,
  label,
  description,
  isOptional,
  ...textareaProps
}: TextAreaFieldProps<T>) {
  const id = useId();
  const { register, getFieldState } = useFormContext<T>();
  const formState = useFormState<T>({ name });
  const { error } = getFieldState(name, formState);
  const describedBy = [description && `${id}-description`, error && `${id}-error`].filter(Boolean).join(' ');

  return (
    <Field data-invalid={!!error}>
      <FieldLabel htmlFor={id} required={textareaProps.required}>
        {label}
        {isOptional && <span className="font-normal text-muted-foreground">(optional)</span>}
      </FieldLabel>
      <Textarea
        {...textareaProps}
        id={id}
        aria-invalid={!!error}
        aria-describedby={describedBy || undefined}
        {...register(name)}
      />
      {description && <FieldDescription id={`${id}-description`}>{description}</FieldDescription>}
      <FieldError id={`${id}-error`} errors={[error]} />
    </Field>
  );
}
