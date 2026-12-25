'use client';

import { XIcon } from 'lucide-react';
import { useEffect, useId, useRef, useState, type ChangeEvent, type ComponentProps, type ReactNode } from 'react';

import { DateInput } from '@/components/dateInput';
import { Button } from '@/components/ui/button';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { cn } from '@/lib/utils';

export type TextInputProps = Omit<ComponentProps<typeof Input>, 'value' | 'onValueChange'> & {
  label: string;
  /** Keeps the label for screen readers only. Use it where the context already names the field. */
  hideLabel?: boolean;
  /** Shown at the end of the label's row, such as "Forgot password?". */
  labelAction?: ReactNode;
  /** Help under the field. Screen readers read it with the field. */
  description?: ReactNode;
  error?: { message?: string };
  /** Decoration inside the start of the input, such as a search icon. */
  startIcon?: ReactNode;
  /** A button inside the end of the input, such as the one that shows a password. */
  endAction?: ReactNode;
  /** For the width and placement of the whole field. `className` styles the input. */
  containerClassName?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  /** Calls `onValueChange` only after typing pauses for this long. Needs `value`. */
  debounceMs?: number;
};

/** The one labelled input of the app. In a react-hook-form form use `TextField`, which is built on it. */
export function TextInput({
  id,
  label,
  hideLabel = false,
  labelAction,
  description,
  error,
  startIcon,
  endAction,
  containerClassName,
  className,
  value,
  onValueChange,
  onChange,
  debounceMs,
  ...inputProps
}: TextInputProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const describedBy = [description && `${inputId}-description`, error && `${inputId}-error`].filter(Boolean).join(' ');

  // What is typed shows at once. A change of `value` from outside, such as the Back button, replaces it.
  const isDebounced = !!debounceMs && value !== undefined;
  const [draft, setDraft] = useState(value);
  const [lastValue, setLastValue] = useState(value);
  if (value !== lastValue) {
    setLastValue(value);
    setDraft(value);
  }

  // A waiting call is dropped when the field goes away or its value is replaced.
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), [value]);

  const shownValue = isDebounced ? draft : value;

  // A search field gets its own clear button: the browser's cannot be animated, and not every browser has one.
  const isClearable = inputProps.type === 'search' && !endAction && value !== undefined;
  const isClearShown = isClearable && !!shownValue && !inputProps.disabled && !inputProps.readOnly;

  // Clearing is a deliberate act, so it does not wait for the debounce.
  const clear = () => {
    clearTimeout(timer.current);
    setDraft('');
    onValueChange?.('');
    document.getElementById(inputId)?.focus();
  };

  // A date field gets the app's calendar, because the browser's cannot be styled.
  const dateType = (['date', 'datetime-local'] as const).find((type) => type === inputProps.type);

  const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
    onChange?.(event);
    const next = event.target.value;
    if (!isDebounced) return onValueChange?.(next);
    setDraft(next);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => onValueChange?.(next), debounceMs);
  };

  const controlProps = {
    ...inputProps,
    id: inputId,
    className: cn(
      startIcon && 'pl-12',
      (endAction || isClearable) && 'pr-13',
      isClearable && '[&::-webkit-search-cancel-button]:appearance-none',
      className,
    ),
    value: shownValue,
    onChange: handleChange,
    'aria-invalid': !!error,
    'aria-describedby': describedBy || undefined,
  };

  return (
    <Field data-invalid={!!error} className={containerClassName}>
      <div
        className={cn('flex flex-wrap items-center justify-between gap-x-3', hideLabel && !labelAction && 'sr-only')}
      >
        <FieldLabel htmlFor={inputId} required={inputProps.required} className={cn(hideLabel && 'sr-only')}>
          {label}
        </FieldLabel>
        {labelAction}
      </div>
      <div className="relative">
        {startIcon && (
          <span
            aria-hidden
            className="pointer-events-none absolute inset-y-0 left-4 flex items-center text-muted-foreground [&_svg]:size-5"
          >
            {startIcon}
          </span>
        )}
        {dateType ? <DateInput {...controlProps} type={dateType} label={label} /> : <Input {...controlProps} />}
        {isClearable && (
          <div className="absolute inset-y-0 right-0.5 flex items-center">
            {/* Always there, so that it can animate out. `invisible` also takes it away from keyboard and screen reader. */}
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Clear search"
              onClick={clear}
              className={cn(
                'text-muted-foreground transition-[opacity,scale,rotate,visibility,background-color] duration-200 ease-out motion-reduce:transition-none',
                !isClearShown && 'invisible scale-50 -rotate-90 opacity-0',
              )}
            >
              <XIcon aria-hidden />
            </Button>
          </div>
        )}
        {endAction && <div className="absolute inset-y-0 right-0.5 flex items-center">{endAction}</div>}
      </div>
      {description && <FieldDescription id={`${inputId}-description`}>{description}</FieldDescription>}
      <FieldError id={`${inputId}-error`} errors={[error]} />
    </Field>
  );
}
