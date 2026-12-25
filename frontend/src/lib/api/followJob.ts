import { api } from './client';
import { ApiError } from './errors';
import { urls } from './urls';

/** Work that the server does later. `done` and `failed` are final. */
export type BackgroundJobStatus = 'queued' | 'running' | 'done' | 'failed';

const POLL_MS = 3_000;
const STOP_AFTER_MS = 3 * 60_000;

const wait = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const stop = () => {
      clearTimeout(timer);
      reject(signal?.reason);
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', stop);
      resolve();
    }, ms);
    if (signal?.aborted) stop();
    else signal?.addEventListener('abort', stop, { once: true });
  });

/**
 * Asks every 3 seconds until the job ends. "running" means that it takes longer than usual: it goes on
 * in the background, so say that and load the record again later.
 */
export async function followJob(jobId: string, signal?: AbortSignal): Promise<'done' | 'failed' | 'running'> {
  const stopAt = Date.now() + STOP_AFTER_MS;
  while (Date.now() < stopAt) {
    await wait(POLL_MS, signal);
    try {
      const { status } = await api.get<{ status: BackgroundJobStatus }>(urls.BACKGROUND_JOBS.DETAIL(jobId), { signal });
      if (status === 'done' || status === 'failed') return status;
    } catch (error) {
      // A lost connection or a busy server does not stop the job.
      const isTemporary = error instanceof ApiError && (error.status === 0 || error.status >= 500);
      if (!isTemporary) throw error;
    }
  }
  return 'running';
}
