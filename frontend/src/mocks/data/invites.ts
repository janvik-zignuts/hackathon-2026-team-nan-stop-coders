import type { Invite } from '@/features/invites/types';

const DAY_MS = 24 * 60 * 60 * 1000;
const daysFromNow = (days: number) => new Date(Date.now() + days * DAY_MS).toISOString();

const details = { candidate_name: 'Meera Joshi', job_title: 'Frontend engineer', organisation_name: 'Acme Hiring' };

/** Readable tokens for testing. Real ones are long and random, so they cannot be guessed. */
export const invites: (Invite & { token: string })[] = [
  { token: 'demo-valid', ...details, expires_at: daysFromNow(7) },
  { token: 'demo-expired', ...details, expires_at: daysFromNow(-1) },
];
