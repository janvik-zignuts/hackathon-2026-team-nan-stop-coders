import type { ComponentProps } from 'react';

import type { Badge } from '@/components/ui/badge';

/** Where a candidate is in the hiring flow, in order. */
export const CANDIDATE_STATUSES = [
  'added',
  'invited',
  'in_progress',
  'completed',
  'shortlisted',
  'on_hold',
  'rejected',
] as const;

export type CandidateStatus = (typeof CANDIDATE_STATUSES)[number];

/** One label and badge for each status, so every screen shows it the same way. */
export const candidateStatusDisplay: Record<
  CandidateStatus,
  { label: string; variant: ComponentProps<typeof Badge>['variant'] }
> = {
  added: { label: 'Added', variant: 'secondary' },
  invited: { label: 'Invited', variant: 'secondary' },
  in_progress: { label: 'In progress', variant: 'secondary' },
  completed: { label: 'Completed', variant: 'success' },
  shortlisted: { label: 'Shortlisted', variant: 'sun' },
  on_hold: { label: 'On hold', variant: 'warning' },
  rejected: { label: 'Rejected', variant: 'destructive' },
};
