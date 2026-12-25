import { ApiError } from '@/lib/api/errors';

/**
 * Renames the API's plan errors to the form's fields. `prefix` is added where the plan is the whole body,
 * and the amount is typed in rupees under another name.
 */
export function toPlanFieldErrors(error: unknown, prefix = ''): unknown {
  if (!(error instanceof ApiError)) return error;
  const fieldErrors = Object.fromEntries(
    Object.entries(error.fieldErrors).map(([field, message]) => [
      `${prefix}${field}`.replace(/\.amount_minor$/, '.amount'),
      message,
    ]),
  );
  return new ApiError(error.status, error.message, fieldErrors, error.requestId);
}
