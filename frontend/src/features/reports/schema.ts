// The limits are the backend's own: reviews/schemas.py and interviews/schemas.py.
import * as z from 'zod';

import { OUTCOMES } from './types';

const LONGEST_WINDOW_MS = 60 * 24 * 60 * 60 * 1000;
const text = z.string().trim().max(2000, 'Use 2,000 characters or fewer.');

/** `opensInterview`: moving forward opens an interview, which needs a time. */
export const createDecisionSchema = (opensInterview: boolean) =>
  z
    .object({
      outcome: z.enum(OUTCOMES, 'Choose a decision.'),
      reason: text,
      /** As `datetime-local` inputs give them. The names are the API's, so its errors find their field. */
      window: z.object({ starts_at: z.string(), ends_at: z.string() }),
    })
    .superRefine(({ outcome, reason, window }, context) => {
      const add = (path: string[], message: string) => context.addIssue({ code: 'custom', path, message });
      if (outcome !== 'end_hold' && reason.length < 5) add(['reason'], 'Write at least 5 characters.');
      if (outcome !== 'move_forward' || !opensInterview) return;

      const [start, end] = [window.starts_at, window.ends_at].map((value) => new Date(value).getTime());
      if (!window.starts_at) add(['window', 'starts_at'], 'Choose when it opens.');
      if (!window.ends_at) add(['window', 'ends_at'], 'Choose when it closes.');
      else if (end <= Date.now()) add(['window', 'ends_at'], 'Choose a time in the future.');
      else if (end <= start) add(['window', 'ends_at'], 'Choose a time after it opens.');
      else if (end - start > LONGEST_WINDOW_MS) add(['window', 'ends_at'], 'Choose at most 60 days after it opens.');
    });
export type DecisionInput = z.infer<ReturnType<typeof createDecisionSchema>>;

/** `needsNote`: a concern about a browser warning needs a note, one about a voice event does not. */
export const createCheckReviewSchema = (needsNote: boolean) =>
  z
    .object({
      review: z.enum(['', 'no_problem', 'not_sure', 'concern']).refine((value): boolean => !!value, 'Choose one.'),
      note: text,
    })
    .refine(({ review, note }) => !needsNote || review !== 'concern' || !!note, {
      path: ['note'],
      message: 'Write a note when it is a concern.',
    });
export type CheckReviewInput = z.infer<ReturnType<typeof createCheckReviewSchema>>;
