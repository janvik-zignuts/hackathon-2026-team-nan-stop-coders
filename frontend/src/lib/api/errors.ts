export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** Messages by field name, from FastAPI's 422 response. */
    readonly fieldErrors: Record<string, string> = {},
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

type FastApiIssue = { loc: (string | number)[]; msg: string };

export function toApiError(body: unknown, status: number): ApiError {
  const detail = (body as { detail?: unknown } | undefined)?.detail;
  if (Array.isArray(detail)) {
    const fieldErrors = Object.fromEntries(
      (detail as FastApiIssue[]).map((issue) => [issue.loc.slice(1).join('.'), issue.msg]),
    );
    return new ApiError(status, 'Please check the highlighted fields.', fieldErrors);
  }
  return new ApiError(status, typeof detail === 'string' ? detail : 'Something went wrong. Please try again.');
}
