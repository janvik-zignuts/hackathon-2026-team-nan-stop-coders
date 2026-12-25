export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** Messages by field name, from the backend's 422 response. */
    readonly fieldErrors: Record<string, string> = {},
    /**
     * From the `X-Request-Id` response header, when the backend sends one. The backend already logs
     * a matching `request_id` against every error and audit row, so this is what a backend developer
     * needs to find the same request in their log, without the frontend exposing the backend's URL.
     */
    readonly requestId?: string,
    /** The answer's `data`, such as the `application_id` of the person who is already in progress. */
    readonly data: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = 'ApiError';
  }

  /** A code from the backend that says why, such as `too_early`. Only some answers have one. */
  get reason(): string | undefined {
    return typeof this.data.reason === 'string' ? this.data.reason : undefined;
  }
}

// The backend's error envelope (backend/src/exceptions.py). `field` starts with its location: "body.email".
type ErrorEnvelope = {
  message?: string;
  data?: (Record<string, unknown> & { errors?: { field: string; error: string }[] }) | null;
};

// A rule about a field that the backend checks on the whole form: "name: This field cannot be empty."
const NAMED_FIELD = /^(\w+): (.+)$/;

export function toApiError(body: unknown, status: number, requestId?: string): ApiError {
  const { message, data } = (body ?? {}) as ErrorEnvelope;
  if (Array.isArray(data?.errors)) {
    const fieldErrors = Object.fromEntries(
      data.errors.map(({ field, error }) => {
        const name = field.split('.').slice(1).join('.'); // empty for a rule about the whole form
        const text = error.replace(/^Value error, /, ''); // Pydantic's prefix
        const named = name ? null : NAMED_FIELD.exec(text);
        return named ? [named[1], named[2]] : [name, text];
      }),
    );
    return new ApiError(status, 'Please check the highlighted fields.', fieldErrors, requestId, data);
  }
  return new ApiError(status, message || 'Something went wrong. Please try again.', {}, requestId, data ?? {});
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
