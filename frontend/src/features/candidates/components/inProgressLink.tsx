import { ApiError } from '@/lib/api/errors';

/** The application of a person who is already in progress, from a refused save. Empty for any other error. */
export function getInProgressId(error: unknown): string {
  const id = error instanceof ApiError ? error.data.application_id : undefined;
  return typeof id === 'string' ? id : '';
}

/** Opens in a new tab, so that what was typed stays. */
export function InProgressLink({ applicationId }: { applicationId: string }) {
  return (
    <a
      href={`/candidates/${encodeURIComponent(applicationId)}`}
      target="_blank"
      rel="noopener"
      className="inline-block py-1 font-bold text-primary underline underline-offset-4 hover:text-primary-hover"
    >
      Open their profile (new tab)
    </a>
  );
}
