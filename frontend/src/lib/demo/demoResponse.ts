type DemoOptions = { signal?: AbortSignal; delayMs?: number };

/**
 * Stands in for an API answer until the endpoint exists: a copy of the value, after a short wait.
 * Only a feature's `api/*Service.ts` calls this. To connect the real API, replace that call with `api.get` and so on.
 */
export function demoResponse<T>(value: T, { signal, delayMs = 250 }: DemoOptions = {}): Promise<T> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(signal.reason);
    const onAbort = () => {
      clearTimeout(timer);
      reject(signal?.reason);
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve(structuredClone(value));
    }, delayMs);
    signal?.addEventListener('abort', onAbort, { once: true });
  });
}
