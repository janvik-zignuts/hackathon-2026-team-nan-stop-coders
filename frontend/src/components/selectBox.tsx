'use client';

import type { Ref } from 'react';

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { cn } from '@/lib/utils';

export type SelectOption = { value: string; label: string };

/** Options whose label is also their value. */
export const toOptions = (labels: readonly string[]): SelectOption[] =>
  labels.map((label) => ({ value: label, label }));

export type SelectBoxProps = {
  options: readonly SelectOption[];
  /** An empty string means nothing is chosen. */
  value: string;
  onValueChange: (value: string) => void;
  placeholder?: string;
  id?: string;
  onBlur?: () => void;
  disabled?: boolean;
  className?: string;
  ref?: Ref<HTMLButtonElement>;
  'aria-label'?: string;
  'aria-invalid'?: boolean;
  'aria-required'?: boolean;
  'aria-describedby'?: string;
};

/** The shared select with its options. Pair `id` with a label, or set `aria-label`. */
export function SelectBox({
  options,
  value,
  onValueChange,
  placeholder = 'Choose one',
  className,
  ...triggerProps
}: SelectBoxProps) {
  return (
    <Select items={options} value={value || null} onValueChange={(next) => onValueChange(next ?? '')}>
      <SelectTrigger {...triggerProps} className={cn('w-full', className)}>
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
