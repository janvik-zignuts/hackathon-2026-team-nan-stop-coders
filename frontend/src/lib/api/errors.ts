export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** Messages by field name, from the backend's 422 response. */
    readonly fieldErrors: Record<string, string> = {},
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

// The backend's error envelope (backend/src/exceptions.py). `field` starts with its location: "body.email".
type ErrorEnvelope = { message?: string; data?: { errors?: { field: string; error: string }[] } };

export function toApiError(body: unknown, status: number): ApiError {
  const { message, data } = (body ?? {}) as ErrorEnvelope;
  if (Array.isArray(data?.errors)) {
    const fieldErrors = Object.fromEntries(
      data.errors.map(({ field, error }) => [field.split('.').slice(1).join('.'), error]),
    );
    return new ApiError(status, 'Please check the highlighted fields.', fieldErrors);
  }
  return new ApiError(status, message || 'Something went wrong. Please try again.');
}

// `fetch` itself rejecting (no connection, DNS, CORS) or our own timeout, as opposed to an HTTP error
// response. Status 0 marks "never reached the server" so UI and retry logic can tell the two apart.
export function toNetworkError(cause: unknown): ApiError {
  const timedOut = cause instanceof DOMException && cause.name === 'TimeoutError';
  return new ApiError(
    0,
    timedOut
      ? 'The request took too long. Please try again.'
      : 'Unable to reach the server. Check your connection and try again.',
  );
}
