'use client';

import { useId, useState } from 'react';
import { useController, useFormContext } from 'react-hook-form';

import { TextField } from '@/components/form/textField';
import { SelectBox } from '@/components/selectBox';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { WORK_FIELD_LABELS, WORK_FIELDS } from '@/lib/workFields';

import type { JobInput } from '../schema';

const DOMAINS = WORK_FIELDS.map((field) => WORK_FIELD_LABELS[field]);
const OTHER = 'other';
const OPTIONS = [...DOMAINS.map((label) => ({ value: label, label })), { value: OTHER, label: 'Another domain' }];

/**
 * The kind of work, which AI reads when it writes the skills, rounds and questions. The API keeps it as free text
 * in `industry`, so the words are saved, and any other domain can be typed. Use inside FormProvider.
 */
export function DomainField({ disabled }: { disabled?: boolean }) {
  const id = useId();
  const { setValue, clearErrors } = useFormContext<JobInput>();
  const { field, fieldState } = useController<JobInput, 'industry'>({ name: 'industry' });
  const [isOther, setIsOther] = useState(() => !!field.value && !DOMAINS.includes(field.value));
  // With another domain, the text field shows the mistake.
  const error = isOther ? undefined : fieldState.error;

  return (
    <div className="grid items-start gap-4 sm:grid-cols-2">
      <Field data-invalid={!!error}>
        <FieldLabel htmlFor={id} required>
          Domain
        </FieldLabel>
        <SelectBox
          id={id}
          ref={isOther ? undefined : field.ref}
          options={OPTIONS}
          placeholder="Choose a domain"
          value={isOther ? OTHER : field.value}
          disabled={disabled}
          aria-required
          aria-invalid={!!error}
          aria-describedby={`${id}-description ${id}-error`}
          // Going on to the text field is not a mistake yet.
          onBlur={isOther ? undefined : field.onBlur}
          onValueChange={(value) => {
            setIsOther(value === OTHER);
            if (value !== OTHER) return field.onChange(value);
            setValue('industry', '', { shouldDirty: true });
            clearErrors('industry');
          }}
        />
        <FieldDescription id={`${id}-description`}>
          AI prepares skills, rounds and questions that fit this kind of work.
        </FieldDescription>
        <FieldError id={`${id}-error`} errors={[error]} />
      </Field>
      {isOther && (
        <TextField<JobInput>
          name="industry"
          label="Name of the domain"
          placeholder="Hospitality"
          autoComplete="off"
          maxLength={200}
          required
          disabled={disabled}
        />
      )}
    </div>
  );
}
