import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';
import { ApiError } from '@/lib/api/errors';

// Puts API errors on their fields, or on the form when no field matches.
export function applyServerErrors<T extends FieldValues>(
  error: unknown,
  fields: readonly Path<T>[],
  setError: UseFormSetError<T>,
): Path<T>[] {
  const fieldErrors = error instanceof ApiError ? error.fieldErrors : {};
  const rejected = fields.filter((field) => fieldErrors[field]);
  for (const field of rejected) {
    setError(field, { type: 'server', message: fieldErrors[field] });
  }
  if (rejected.length === 0) {
    const message = error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';
    setError('root.server', { type: 'server', message });
  }
  return rejected;
}
