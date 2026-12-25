import type { ApiError } from '@/lib/api/errors';

// Reasons of the backend: voice_interviews/service.py and StartProblem in attempts/constants.py.

/** Entering again cannot work until someone changes something. */
const FINAL_REASONS: ReadonlySet<string | undefined> = new Set([
  'text_only',
  'started_in_writing',
  'no_credits',
  'not_open',
  'interview_limit_reached',
  'campaign_not_active',
  'step_not_available',
]);

/** The start screen loads again after these and shows the right step, so they need no message. */
const RELOAD_REASONS: ReadonlySet<string | undefined> = new Set(['too_early', 'consent_needed', 'finished', 'stopped']);

export const isFinalRefusal = (error: ApiError | null): boolean => FINAL_REASONS.has(error?.reason);

export const isReloadRefusal = (error: ApiError | null): boolean => RELOAD_REASONS.has(error?.reason);

/** The title for a link or a code that opens nothing. Null when the reason is another one. */
export function getInvitationTitle(reason: string | undefined, kind: 'link' | 'code'): string | null {
  if (reason === 'expired') return `This ${kind} has expired`;
  if (reason === 'revoked') return 'This invitation was withdrawn';
  if (reason === 'not_found') return `This ${kind} is not valid`;
  return null;
}
