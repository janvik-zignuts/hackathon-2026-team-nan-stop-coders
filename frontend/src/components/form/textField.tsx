'use client';

import { useId, type ComponentProps, type ReactNode } from 'react';
import { useFormContext, useFormState, type FieldValues, type Path } from 'react-hook-form';

import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

export type TextFieldProps<T extends FieldValues> = Omit<ComponentProps<typeof Input>, 'name' | 'id'> & {
  name: Path<T>;
  label: string;
  /** Help under the field. Screen readers read it with the field. */
  description?: ReactNode;
  /** Shown at the end of the label's row, such as "Forgot password?". */
  labelAction?: ReactNode;
};

/** Use inside FormProvider. */
export function TextField<T extends FieldValues>({
  name,
  label,
  description,
  labelAction,
  ...inputProps
}: TextFieldProps<T>) {
  const id = useId();
  const { register, getFieldState } = useFormContext<T>();
  const formState = useFormState<T>({ name });
  const { error } = getFieldState(name, formState);
  const describedBy = [description && `${id}-description`, error && `${id}-error`].filter(Boolean).join(' ');

  return (
    <Field data-invalid={!!error}>
      <div className="flex flex-wrap items-center justify-between gap-x-3">
        <FieldLabel htmlFor={id}>{label}</FieldLabel>
        {labelAction}
      </div>
      <Input
        {...inputProps}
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
