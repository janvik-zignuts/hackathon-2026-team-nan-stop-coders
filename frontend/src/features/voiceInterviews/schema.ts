import { isValid, parseISO } from 'date-fns';
import * as z from 'zod';

// Mirrors InvitationCreate and EventReview in backend/src/voice_interviews/schemas.py.
export const MAX_QUESTIONS = 10;
/** Our own rule. The backend allows 60 days. */
export const MAX_WINDOW_HOURS = 24;

const question = z.object({
  text: z.string().trim().min(1, 'Write the question.').max(1000, 'Use at most 1,000 characters.'),
  // The backend refuses a question without a skill of the job.
  skill: z.string().min(1, 'Choose a skill.'),
  asked_by: z.enum(['hr', 'domain', 'manager']),
  is_practical: z.boolean(),
});

/** The browser gives an empty text for a date that is not finished or does not exist, such as 31 February. */
function getTimeProblem(value: string): string | null {
  if (!value) return 'Enter a full, valid date and time.';
  if (!/^[1-9]\d{3}-/.test(value)) return 'Enter the year with 4 digits, such as 2026.';
  return isValid(parseISO(value)) ? null : 'Enter a full, valid date and time.';
}

/** The times are what a `datetime-local` input gives, on the reader's own clock. A campaign has its own. */
export const inviteSchema = z
  .object({
    hasTimes: z.boolean(),
    starts_at: z.string(),
    ends_at: z.string(),
    minutes: z.string(),
    recording_mode: z.enum(['off', 'audio', 'video']),
    isProctored: z.boolean(),
    questions: z.array(question).max(MAX_QUESTIONS),
  })
  .superRefine(({ hasTimes, starts_at, ends_at }, context) => {
    if (!hasTimes) return;
    const add = (path: 'starts_at' | 'ends_at', message: string) =>
      context.addIssue({ code: 'custom', path: [path], message });
    const startsProblem = getTimeProblem(starts_at);
    const endsProblem = getTimeProblem(ends_at);
    if (startsProblem) add('starts_at', startsProblem);
    if (endsProblem) return add('ends_at', endsProblem);
    const end = parseISO(ends_at).getTime();
    if (end <= Date.now()) return add('ends_at', 'Choose a time in the future.');
    if (startsProblem) return;
    // On both fields, because either one can be the wrong one.
    const length = end - parseISO(starts_at).getTime();
    if (length <= 0) {
      add('starts_at', 'Choose a time before it closes.');
      add('ends_at', 'Choose a time after it opens.');
    } else if (length > MAX_WINDOW_HOURS * 60 * 60 * 1000) {
      add('starts_at', `Choose a time at most ${MAX_WINDOW_HOURS} hours before it closes.`);
      add('ends_at', `Choose a time at most ${MAX_WINDOW_HOURS} hours after it opens.`);
    }
  });
export type InviteFormInput = z.infer<typeof inviteSchema>;

export const eventReviewSchema = z.object({
  // Empty until someone chooses.
  review: z.enum(['', 'no_problem', 'not_sure', 'concern']).refine((value): boolean => value !== '', 'Choose one.'),
  note: z.string().trim().max(2000, 'Use at most 2,000 characters.'),
});
export type EventReviewFormInput = z.infer<typeof eventReviewSchema>;
