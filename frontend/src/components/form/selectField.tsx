'use client';

import { useId, type ReactNode } from 'react';
import { Controller, useFormContext, type FieldValues, type Path } from 'react-hook-form';

import { SelectBox, type SelectOption } from '@/components/selectBox';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';

type SelectFieldProps<T extends FieldValues> = {
  name: Path<T>;
  label: string;
  options: readonly SelectOption[];
  placeholder?: string;
  description?: ReactNode;
  /** Shown at the end of the label's row. */
  labelAction?: ReactNode;
  /** Adds "(optional)" to the label. */
  isOptional?: boolean;
  /** Shows a star on the label. */
  required?: boolean;
  disabled?: boolean;
  /** Other fields whose rules depend on this one. They are checked again when it changes. */
  deps?: Path<T>[];
};

/** Use inside FormProvider. */
export function SelectField<T extends FieldValues>({
  name,
  label,
  description,
  labelAction,
  isOptional,
  required,
  deps,
  ...selectProps
}: SelectFieldProps<T>) {
  const id = useId();
  const { control } = useFormContext<T>();

  return (
    <Controller
      control={control}
      name={name}
      rules={{ deps }}
      render={({ field, fieldState }) => (
        <Field data-invalid={fieldState.invalid}>
          <div className="flex flex-wrap items-center justify-between gap-x-3">
            <FieldLabel htmlFor={id} required={required}>
              {label}
              {isOptional && <span className="font-normal text-muted-foreground">(optional)</span>}
            </FieldLabel>
            {labelAction}
          </div>
          <SelectBox
            {...selectProps}
            id={id}
            ref={field.ref}
            value={field.value ?? ''}
            onValueChange={field.onChange}
            onBlur={field.onBlur}
            aria-invalid={fieldState.invalid}
            aria-required={required}
            aria-describedby={
              [description && `${id}-description`, fieldState.error && `${id}-error`].filter(Boolean).join(' ') ||
              undefined
            }
          />
          {description && <FieldDescription id={`${id}-description`}>{description}</FieldDescription>}
          <FieldError id={`${id}-error`} errors={[fieldState.error]} />
        </Field>
      )}
    />
  );
}
