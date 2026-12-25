import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';

import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { getMissing, readMissing } from '../../missing';
import type { PositionBrief } from '../../types';

/** Puts a refused save on the form. When the setup would become incomplete, the message says what is missing. */
export function showSaveProblem<T extends FieldValues>(
  error: unknown,
  fields: readonly Path<T>[],
  setError: UseFormSetError<T>,
  positions: readonly PositionBrief[],
) {
  const missing = getMissing(error);
  if (error instanceof ApiError && missing.length) {
    const lines = missing.map((item) => readMissing(item, positions).text).join('. ');
    setError('root.server', { type: 'server', message: `${error.message} Still missing: ${lines}.` });
    return;
  }
  applyServerErrors(error, fields, setError);
}
