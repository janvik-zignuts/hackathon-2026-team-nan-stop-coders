import { toApiError } from './errors';

type Options = { body?: unknown; signal?: AbortSignal };

const TIMEOUT_MS = 15_000;

/** Sends to the browser mock when it is switched on. Otherwise the mock is not in the bundle. */
async function send(url: string, init: RequestInit): Promise<Response> {
  if (process.env.NEXT_PUBLIC_API_MOCKING === 'true') {
    const { mockFetch } = await import('@/mocks/mockFetch');
    return mockFetch(url, init);
  }
  return fetch(url, init);
}

async function request<T>(method: string, path: string, { body, signal }: Options = {}): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  const response = await send(`/api/v1${path}`, {
    method,
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  // The backend wraps every answer: { status_code, message, data }.
  const envelope = await response.json().catch(() => undefined);
  if (!response.ok) throw toApiError(envelope, response.status);
  return envelope?.data as T;
}

export const api = {
  get: <T>(path: string, options?: Pick<Options, 'signal'>) => request<T>('GET', path, options),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, { body }),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, { body }),
  patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, { body }),
  delete: <T>(path: string) => request<T>('DELETE', path),
};
