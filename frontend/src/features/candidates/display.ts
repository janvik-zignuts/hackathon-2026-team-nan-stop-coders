import { isToday } from 'date-fns';

import { formatDay } from '@/lib/formatDate';

import type { Candidate } from './types';

/** "today" or "on 25 Dec 2026", after the word "Added". */
export const formatAdded = ({ addedAt, addedBy }: Pick<Candidate, 'addedAt' | 'addedBy'>) =>
  `Added ${isToday(new Date(addedAt)) ? 'today' : `on ${formatDay(addedAt)}`} by ${addedBy}`;

export const getFirstName = (name: string) => name.trim().split(/\s+/)[0];

export const countCandidates = (count: number) => `${count} ${count === 1 ? 'candidate' : 'candidates'}`;

/** For focus after the content around the last action is replaced. */
export const focusOnMount = (node: HTMLElement | null) => node?.focus();
