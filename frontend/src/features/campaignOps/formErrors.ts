import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';

import { ApiError } from '@/lib/api/errors';
import { notify } from '@/lib/notify';

import { errorText } from './display';

/**
 * Puts the API's messages on the form's fields. `names` maps the API's field name to the form's.
 * A message for a field the form does not have is shown on the form itself, so nothing is lost.
 */
export function applyApiErrors<T extends FieldValues>(
  error: unknown,
  names: Record<string, Path<T>>,
  setError: UseFormSetError<T>,
) {
  const fieldErrors = Object.entries(error instanceof ApiError ? error.fieldErrors : {});
  // A conflict reloads the data, which can build the form again and lose what is written on it.
  if (error instanceof ApiError && error.status === 409) notify.danger(errorText(error));
  const unmatched: string[] = [];
  let isFirst = true;
  for (const [apiName, message] of fieldErrors) {
    const name = names[apiName];
    if (!name) {
      unmatched.push(apiName ? `${apiName}: ${message}` : message);
      continue;
    }
    setError(name, { type: 'server', message }, { shouldFocus: isFirst });
    isFirst = false;
  }
  if (!fieldErrors.length || unmatched.length) {
    setError('root.server', { type: 'server', message: unmatched.join(' ') || errorText(error) });
  }
}
