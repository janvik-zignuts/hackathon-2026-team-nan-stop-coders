'use client';

import { CircleCheckIcon } from 'lucide-react';
import { useWatch, type FieldValues, type Path } from 'react-hook-form';

type PasswordLengthHintProps<T extends FieldValues> = { name: Path<T>; minLength: number };

/** Counts down to the shortest allowed password. Pass it as the field's `description`. */
export function PasswordLengthHint<T extends FieldValues>({ name, minLength }: PasswordLengthHintProps<T>) {
  const length = String(useWatch<T>({ name }) ?? '').length;
  const missing = minLength - length;

  // Indented by the input's padding, so the hint lines up with the typed text.
  if (missing <= 0) {
    return (
      <span className="flex items-center gap-1.5 pl-4 font-bold text-success-foreground">
        <CircleCheckIcon aria-hidden className="size-4 shrink-0" />
        Good length
      </span>
    );
  }
  return (
    <span className="block pl-4">
      {length === 0
        ? `At least ${minLength} characters`
        : `${missing} more ${missing === 1 ? 'character' : 'characters'} needed`}
    </span>
  );
}
