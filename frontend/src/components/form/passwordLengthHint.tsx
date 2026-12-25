'use client';

import { useWatch, type FieldValues, type Path } from 'react-hook-form';

import { Badge } from '@/components/ui/badge';

type PasswordLengthHintProps<T extends FieldValues> = { name: Path<T>; minLength: number };

/** Counts down to the shortest allowed password. Pass it as the field's `description`. */
export function PasswordLengthHint<T extends FieldValues>({ name, minLength }: PasswordLengthHintProps<T>) {
  const length = String(useWatch<T>({ name }) ?? '').length;
  const missing = minLength - length;

  if (missing <= 0) return <Badge variant="success">Good length</Badge>;
  if (length === 0) return <Badge variant="secondary">At least {minLength} characters</Badge>;
  return (
    <Badge variant="secondary">
      {missing} more {missing === 1 ? 'character' : 'characters'} needed
    </Badge>
  );
}
