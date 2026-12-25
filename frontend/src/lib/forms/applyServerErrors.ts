import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';
import { ApiError } from '@/lib/api/errors';

/** The error of a field, or of something inside it: "skills.2.name" shows on "skills". */
const findFieldError = (fieldErrors: Record<string, string>, field: string): string | undefined =>
  fieldErrors[field] ?? Object.entries(fieldErrors).find(([name]) => name.startsWith(`${field}.`))?.[1];

// Puts API errors on their fields and focuses the first one. What belongs to no field shows on the form.
export function applyServerErrors<T extends FieldValues>(
  error: unknown,
  fields: readonly Path<T>[],
  setError: UseFormSetError<T>,
): Path<T>[] {
  const fieldErrors = error instanceof ApiError ? error.fieldErrors : {};
  const rejected = fields.filter((field) => findFieldError(fieldErrors, field));
  for (const [index, field] of rejected.entries()) {
    setError(field, { type: 'server', message: findFieldError(fieldErrors, field) }, { shouldFocus: index === 0 });
  }
  // The backend names a rule about the whole form with an empty field.
  const formError = fieldErrors[''];
  if (formError || rejected.length === 0) {
    const message = error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';
    setError('root.server', { type: 'server', message: formError ?? Object.values(fieldErrors)[0] ?? message });
  }
  return rejected;
}
