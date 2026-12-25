'use client';

import { useId, useRef, type Ref } from 'react';

import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { cn } from '@/lib/utils';

export type SelectOption<V extends string = string> = { value: V; label: string; disabled?: boolean };

type CommonProps<V extends string> = {
  label: string;
  /** Keeps the label for screen readers only. */
  hideLabel?: boolean;
  options: readonly SelectOption<V>[];
  placeholder?: string;
  description?: string;
  error?: { message?: string };
  disabled?: boolean;
  required?: boolean;
  /** For the width and placement of the whole field. */
  containerClassName?: string;
  onBlur?: () => void;
  ref?: Ref<HTMLButtonElement>;
};

/** `multiple` decides the type of the value: one option, or a list of them. */
export type SelectFieldProps<V extends string> = CommonProps<V> &
  (
    | { multiple?: false; value: V | null; onValueChange: (value: V | null) => void }
    | { multiple: true; value: V[]; onValueChange: (value: V[]) => void }
  );

/** The one dropdown of the app: single choice, or several with `multiple`. */
export function SelectField<V extends string>(props: SelectFieldProps<V>) {
  const {
    label,
    hideLabel = false,
    options,
    placeholder = 'Select',
    description,
    error,
    disabled,
    required,
    containerClassName,
    onBlur,
    ref,
  } = props;
  const id = useId();
  // Opening moves focus into the list. That is not leaving the field, so it must not validate it.
  const isOpen = useRef(false);
  const onOpenChange = (open: boolean) => {
    isOpen.current = open;
  };
  const describedBy = [description && `${id}-description`, error && `${id}-error`].filter(Boolean).join(' ');

  const getLabel = (value: unknown) => options.find((option) => option.value === value)?.label;

  const content = (
    <>
      <SelectTrigger
        id={id}
        ref={ref}
        onBlur={() => {
          if (!isOpen.current) onBlur?.();
        }}
        className="w-full"
        aria-required={required}
        aria-invalid={!!error}
        aria-describedby={describedBy || undefined}
      >
        <SelectValue>
          {(selected: V | V[] | null) => {
            const text = Array.isArray(selected) ? selected.map(getLabel).join(', ') : getLabel(selected);
            return text || <span className="text-muted-foreground">{placeholder}</span>;
          }}
        </SelectValue>
      </SelectTrigger>
      {/* A fixed height, about seven rows, and then it scrolls. Less where the screen has less room. */}
      <SelectContent className="max-h-[min(20rem,var(--available-height))] [scrollbar-width:thin] [scrollbar-color:var(--muted-foreground)_transparent] overscroll-contain">
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value} disabled={option.disabled}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </>
  );

  return (
    <Field data-invalid={!!error} className={containerClassName}>
      <FieldLabel htmlFor={id} required={required} className={cn(hideLabel && 'sr-only')}>
        {label}
      </FieldLabel>
      {/* The select adds a hidden input beside its trigger. The wrapper keeps it out of the field's spacing. */}
      <div>
        {props.multiple ? (
          <Select
            multiple
            value={props.value}
            onValueChange={props.onValueChange}
            onOpenChange={onOpenChange}
            disabled={disabled}
          >
            {content}
          </Select>
        ) : (
          <Select
            value={props.value}
            onValueChange={props.onValueChange}
            onOpenChange={onOpenChange}
            disabled={disabled}
          >
            {content}
          </Select>
        )}
      </div>
      {description && <FieldDescription id={`${id}-description`}>{description}</FieldDescription>}
      <FieldError id={`${id}-error`} errors={[error]} />
    </Field>
  );
}
