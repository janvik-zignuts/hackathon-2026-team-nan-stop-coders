'use client';

import { PlusIcon } from 'lucide-react';
import { useId, useState } from 'react';
import { useController, type FieldValues, type Path } from 'react-hook-form';

import { Chip } from '@/components/chip';
import { Button } from '@/components/ui/button';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

type TagsFieldProps<T extends FieldValues> = {
  name: Path<T>;
  label: string;
  description: string;
  placeholder: string;
  disabled?: boolean;
};

/** A list of short texts. Use inside FormProvider. */
export function TagsField<T extends FieldValues>({
  name,
  label,
  description,
  placeholder,
  disabled,
}: TagsFieldProps<T>) {
  const id = useId();
  const {
    field: { ref, value, onChange, onBlur },
    fieldState: { error },
  } = useController<T>({ name });
  const values: string[] = value;
  const [typed, setTyped] = useState('');
  // The list itself can be wrong, or one text in it.
  const message =
    error?.message ?? (Array.isArray(error) ? (error as { message?: string }[]).find(Boolean)?.message : undefined);

  // Several at once work too: "B.Tech, BCA".
  const add = () => {
    const known = new Set(values.map((value) => value.toLowerCase()));
    const added = typed
      .split(',')
      .map((text) => text.trim())
      .filter((text) => text && !known.has(text.toLowerCase()) && known.add(text.toLowerCase()));
    if (added.length) onChange([...values, ...added]);
    setTyped('');
  };

  return (
    <Field data-invalid={!!message}>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      {values.length > 0 && (
        <ul aria-label={label} className="flex flex-wrap gap-2">
          {values.map((value) => (
            <li key={value} className="max-w-full">
              {disabled ? (
                <Chip className="min-w-0 wrap-anywhere">{value}</Chip>
              ) : (
                <Chip
                  removeLabel={`Remove ${value}`}
                  onRemove={() => onChange(values.filter((item) => item !== value))}
                >
                  <span className="min-w-0 wrap-anywhere">{value}</span>
                </Chip>
              )}
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <Input
          id={id}
          ref={ref}
          autoComplete="off"
          disabled={disabled}
          placeholder={placeholder}
          value={typed}
          aria-invalid={!!message}
          aria-describedby={`${id}-description ${id}-error`}
          onChange={(event) => setTyped(event.target.value)}
          // Leaving the field adds the text, so that saving cannot forget it.
          onBlur={() => {
            add();
            onBlur();
          }}
          onKeyDown={(event) => {
            if (event.key !== 'Enter' || event.nativeEvent.isComposing) return;
            event.preventDefault();
            add();
          }}
        />
        <Button type="button" variant="outline" className="min-h-12" disabled={disabled} onClick={add}>
          <PlusIcon aria-hidden />
          Add
        </Button>
      </div>
      <FieldDescription id={`${id}-description`}>{description}</FieldDescription>
      <FieldError id={`${id}-error`} errors={[message ? { message } : undefined]} />
    </Field>
  );
}
