'use client';

import { useId, type ComponentProps } from 'react';
import { useFormContext, useFormState, type FieldValues, type Path } from 'react-hook-form';

import { Field, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

type Props<T extends FieldValues> = Omit<ComponentProps<typeof Input>, 'name' | 'id'> & {
  name: Path<T>;
  label: string;
};

/** Use inside FormProvider. */
export function TextField<T extends FieldValues>({ name, label, ...inputProps }: Props<T>) {
  const id = useId();
  const { register, getFieldState } = useFormContext<T>();
  const formState = useFormState<T>({ name });
  const { error } = getFieldState(name, formState);

  return (
    <Field data-invalid={!!error}>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <Input
        {...inputProps}
        id={id}
        aria-invalid={!!error}
        aria-describedby={error ? `${id}-error` : undefined}
        {...register(name)}
      />
      <FieldError id={`${id}-error`} errors={[error]} />
    </Field>
  );
}
