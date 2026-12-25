import { ApiError } from '@/lib/api/errors';

import { getTitle, toPositionWords } from './display';
import type { SetupStep } from './searchParams';
import type { MissingItem, PositionBrief } from './types';

export type MissingLine = { text: string; step: SetupStep; positionId: string | null };

// Shorter or clearer words than the API's own. "Who can apply" has no screen of its own there.
const KNOWN: Record<string, { step: SetupStep; text: string }> = {
  'Add a campaign name': { step: 'details', text: 'Add a campaign name' },
  'Add at least one job': { step: 'details', text: 'Add at least one position that takes new people' },
  'Add a job title': { step: 'details', text: 'Add a title' },
  'Add a job description of at least two sentences': {
    step: 'details',
    text: 'Write a description of 40 characters or more',
  },
  'Approve who can apply': { step: 'rules', text: 'Mark "Who can apply" as ready' },
  'Approve the skills': { step: 'skills', text: 'Mark the skills as ready' },
  'Add at least one skill': { step: 'skills', text: 'Add at least one skill' },
  'Make the shares of the skills 100%': { step: 'skills', text: 'Make the skill shares add up to 100%' },
  'Approve the rounds': { step: 'rounds', text: 'Mark the rounds as ready' },
  'Finalise this job': { step: 'review', text: 'Finalise this position' },
};
const FALLBACK: Record<MissingItem['step'], SetupStep> = {
  job: 'details',
  suggestions: 'skills',
  rounds: 'rounds',
  questions: 'questions',
  review: 'review',
};

/** One missing item in the words of the screens, with the setup step that fixes it. */
export function readMissing(item: MissingItem, positions: readonly PositionBrief[]): MissingLine {
  const position = positions.find(({ job_id }) => job_id === item.job_id);
  // For a position the text starts with its title: "Backend developer: Add at least one skill".
  const prefix = item.job_id ? `${position?.title.trim() || 'New job'}: ` : '';
  const body = item.text.startsWith(prefix) ? item.text.slice(prefix.length) : item.text;
  const known = KNOWN[body];
  const text = known?.text ?? toPositionWords(body.replace(/Approve this round$/, 'Mark this round as ready'));
  return {
    text: position ? `${getTitle(position)}: ${text}` : text,
    step: known?.step ?? FALLBACK[item.step],
    positionId: item.job_id,
  };
}

/** What a refused save says is missing. Empty for any other error. */
export function getMissing(error: unknown): MissingItem[] {
  if (!(error instanceof ApiError)) return [];
  return Array.isArray(error.data.missing) ? (error.data.missing as MissingItem[]) : [];
}
