import { toApiError, toNetworkError } from './errors';
import { urls } from './urls';

type Options = {
  body?: unknown;
  signal?: AbortSignal;
  /** For a request that is known to be slow, such as adding 1,000 people. */
  timeoutMs?: number;
};

const TIMEOUT_MS = 15_000;
// Uploading a file takes longer than asking a question.
const UPLOAD_TIMEOUT_MS = 60_000;

// ngrok's free plan answers with a warning page instead of the API unless this header is set.
// Only sent while the backend address is an ngrok one, so other backends never see it.
const NGROK_HEADERS: Record<string, string> = process.env.NEXT_PUBLIC_BACKEND_BASE_URL?.includes('ngrok')
  ? { 'ngrok-skip-browser-warning': 'true' }
  : {};

// A 401 from these is the answer itself, not an expired session.
const NEVER_REFRESH: readonly string[] = [urls.AUTH.LOGIN, urls.AUTH.REFRESH];
// Candidates and visitors are not team users: the team's session is none of their business.
const NOT_TEAM = /^\/(candidate|public)\//;

async function sendJson(method: string, path: string, { body, signal, timeoutMs }: Options = {}): Promise<Response> {
  // The browser writes the Content-Type of a form with files itself.
  const isForm = body instanceof FormData;
  const timeout = AbortSignal.timeout(timeoutMs ?? (isForm ? UPLOAD_TIMEOUT_MS : TIMEOUT_MS));
  try {
    return await fetch(`/api/v1${path}`, {
      method,
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      headers: {
        ...NGROK_HEADERS,
        ...(body !== undefined && !isForm && { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch (error) {
    // The caller's own signal (unmount, query cancellation) aborted this: let TanStack Query see
    // that, not a network error. Anything else — refused connection, DNS, our timeout — is one.
    if (signal?.aborted) throw error;
    throw toNetworkError(error);
  }
}

let refreshing: Promise<boolean> | undefined;

// The backend logs a matching ID against every error it raises; not every response carries this yet.
const requestIdOf = (response: Response) => response.headers.get('x-request-id') ?? undefined;

/**
 * The access cookie lasts minutes and the session days, so a 401 often means "refresh and ask again".
 * Requests that fail together share one refresh. False means that the session is really over.
 * A failure to reach the server throws, so a bad connection does not log anyone out.
 */
function refreshSession(): Promise<boolean> {
  refreshing ??= sendJson('POST', urls.AUTH.REFRESH)
    .then(async (response) => {
      if (response.status >= 500) {
        throw toApiError(await response.json().catch(() => undefined), response.status, requestIdOf(response));
      }
      return response.ok;
    })
    .finally(() => {
      refreshing = undefined;
    });
  return refreshing;
}

async function request<T>(method: string, path: string, options?: Options): Promise<T> {
  let response = await sendJson(method, path, options);
  const canRefresh = !NEVER_REFRESH.includes(path) && !NOT_TEAM.test(path);
  if (response.status === 401 && canRefresh && (await refreshSession())) {
    response = await sendJson(method, path, options);
  }

  // The backend wraps every answer: { status_code, message, data }.
  const envelope = await response.json().catch(() => undefined);
  if (!response.ok) throw toApiError(envelope, response.status, requestIdOf(response));
  return envelope?.data as T;
}

export const api = {
  get: <T>(path: string, options?: Pick<Options, 'signal'>) => request<T>('GET', path, options),
  post: <T>(path: string, body?: unknown, options?: Pick<Options, 'signal' | 'timeoutMs'>) =>
    request<T>('POST', path, { ...options, body }),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, { body }),
  patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, { body }),
  delete: <T>(path: string, body?: unknown) => request<T>('DELETE', path, { body }),
};
