import { isToday } from 'date-fns';
import type { ComponentProps } from 'react';

import type { Badge } from '@/components/ui/badge';
import { formatDay } from '@/lib/formatDate';

import type { Candidate, CandidateStage } from './types';

/** "today" or "on 25 Dec 2026", after the word "Added". */
export const formatAdded = ({ addedAt, addedBy }: Pick<Candidate, 'addedAt' | 'addedBy'>) =>
  `Added ${isToday(new Date(addedAt)) ? 'today' : `on ${formatDay(addedAt)}`} by ${addedBy}`;

export const getFirstName = (name: string) => name.trim().split(/\s+/)[0];

export const countCandidates = (count: number) => `${count} ${count === 1 ? 'candidate' : 'candidates'}`;

/** For focus after the content around the last action is replaced. */
export const focusOnMount = (node: HTMLElement | null) => node?.focus();

/** The candidates list's status badge: `on_hold` wins over `stage`. */
export function candidateStageDisplay(
  stage: CandidateStage,
  onHold: boolean,
): { label: string; variant: ComponentProps<typeof Badge>['variant'] } {
  if (onHold) return { label: 'On hold', variant: 'warning' };
  switch (stage) {
    case 'applied':
      return { label: 'Added', variant: 'secondary' };
    case 'test':
    case 'interview':
      return { label: 'In progress', variant: 'secondary' };
    case 'selected':
      return { label: 'Shortlisted', variant: 'sun' };
    case 'rejected':
      return { label: 'Rejected', variant: 'destructive' };
  }
}
