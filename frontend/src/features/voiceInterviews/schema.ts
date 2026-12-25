import * as z from 'zod';

// Mirrors InvitationCreate and EventReview in backend/src/voice_interviews/schemas.py.
export const MAX_QUESTIONS = 10;
const MAX_WINDOW_MS = 60 * 24 * 60 * 60 * 1000;

const question = z.object({
  text: z.string().trim().min(1, 'Write the question.').max(1000, 'Use at most 1,000 characters.'),
  // The backend refuses a question without a skill of the job.
  skill: z.string().min(1, 'Choose a skill.'),
  asked_by: z.enum(['hr', 'domain', 'manager']),
  is_practical: z.boolean(),
});

/** The times are what a `datetime-local` input gives, on the reader's own clock. A campaign has its own. */
export const inviteSchema = z
  .object({
    hasTimes: z.boolean(),
    starts_at: z.string(),
    ends_at: z.string(),
    minutes: z.string(),
    recording_mode: z.enum(['off', 'audio', 'video']),
    questions: z.array(question).max(MAX_QUESTIONS),
  })
  .superRefine(({ hasTimes, starts_at, ends_at }, context) => {
    if (!hasTimes) return;
    const add = (path: string, message: string) => context.addIssue({ code: 'custom', path: [path], message });
    if (!starts_at) add('starts_at', 'Choose when it opens.');
    if (!ends_at) return add('ends_at', 'Choose when it closes.');
    const end = new Date(ends_at).getTime();
    if (end <= Date.now()) return add('ends_at', 'Choose a time in the future.');
    if (!starts_at) return;
    const length = end - new Date(starts_at).getTime();
    if (length <= 0) add('ends_at', 'Choose a time after it opens.');
    else if (length > MAX_WINDOW_MS) add('ends_at', 'Choose at most 60 days after it opens.');
  });
export type InviteFormInput = z.infer<typeof inviteSchema>;

export const eventReviewSchema = z.object({
  // Empty until someone chooses.
  review: z.enum(['', 'no_problem', 'not_sure', 'concern']).refine((value): boolean => value !== '', 'Choose one.'),
  note: z.string().trim().max(2000, 'Use at most 2,000 characters.'),
});
export type EventReviewFormInput = z.infer<typeof eventReviewSchema>;
