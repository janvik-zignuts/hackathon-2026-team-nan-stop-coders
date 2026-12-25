import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

const FILE_TIMEOUT_MS = 60_000;

/**
 * The resume of one application. The API's link always downloads and works for 5 minutes, so the content is loaded
 * here to show it on the page. `null` when that is not possible: a Word file, or a file storage that does not allow it.
 * Every request is recorded as someone opening the file, so ask only on a click.
 */
export async function loadResumePdf(applicationId: string): Promise<Blob | null> {
  const { url } = await api.get<{ url: string }>(urls.APPLICATIONS.RESUME_LINK(applicationId));
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(FILE_TIMEOUT_MS) });
    const isPdf = response.ok && response.headers.get('content-type')?.startsWith('application/pdf');
    return isPdf ? new Blob([await response.arrayBuffer()], { type: 'application/pdf' }) : null;
  } catch {
    return null;
  }
}
