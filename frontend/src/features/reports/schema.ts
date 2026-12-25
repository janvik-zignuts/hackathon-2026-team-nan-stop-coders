import * as z from 'zod';

import { OUTCOMES, WARNING_REVIEWS, type WindowInput } from './types';

const MAX_TEXT = 2000;
export const MAX_MESSAGE = 5000;
const MAX_WINDOW_MS = 60 * 24 * 60 * 60 * 1000;

const text = z.string().trim().max(MAX_TEXT, 'Use 2,000 characters or fewer.');
const reason = text.min(5, 'Write at least 5 characters.');

export const reasonSchema = z.object({ reason });
export type ReasonInput = z.infer<typeof reasonSchema>;

export type WindowFields = { starts_at: string; ends_at: string };

/** The date and time fields are read in the time zone of this computer, and sent with it. */
export const getTimeZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

const toTime = (value: string) => new Date(value).getTime();

type WindowProblem = { path: keyof WindowFields; message: string };

/** The rules of the API for an interview time. */
export function findWindowProblem({ starts_at, ends_at }: WindowFields): WindowProblem | null {
  if (Number.isNaN(toTime(starts_at))) return { path: 'starts_at', message: 'Choose a date and time.' };
  if (Number.isNaN(toTime(ends_at))) return { path: 'ends_at', message: 'Choose a date and time.' };
  if (toTime(ends_at) <= Date.now()) return { path: 'ends_at', message: 'Choose a time in the future.' };
  if (toTime(ends_at) <= toTime(starts_at)) return { path: 'ends_at', message: 'Choose a time after the start.' };
  if (toTime(ends_at) - toTime(starts_at) > MAX_WINDOW_MS) {
    return { path: 'ends_at', message: 'Choose a time at most 60 days after the start.' };
  }
  return null;
}

export const toWindowInput = ({ starts_at, ends_at }: WindowFields): WindowInput => ({
  starts_at: new Date(starts_at).toISOString(),
  ends_at: new Date(ends_at).toISOString(),
  time_zone: getTimeZone(),
});

const windowShape = { starts_at: z.string(), ends_at: z.string() };

function checkWindow(values: WindowFields, context: { addIssue: (issue: WindowIssue) => void }) {
  const problem = findWindowProblem(values);
  if (problem) context.addIssue({ code: 'custom', path: [problem.path], message: problem.message });
}
type WindowIssue = { code: 'custom'; path: string[]; message: string };

export const windowSchema = z.object({ ...windowShape, notify: z.boolean() }).superRefine(checkWindow);
export const secondTryWindowSchema = z.object(windowShape).superRefine(checkWindow);
export type WindowFormInput = z.infer<typeof windowSchema>;

/** `needsWindow`: moving forward opens the interview. */
export const createDecisionSchema = (needsWindow: boolean) =>
  z
    .object({ outcome: z.enum(OUTCOMES, 'Choose a decision.'), reason: text, ...windowShape })
    .superRefine((values, context) => {
      if (values.outcome !== 'end_hold' && values.reason.length < 5) {
        context.addIssue({ code: 'custom', path: ['reason'], message: 'Write at least 5 characters.' });
      }
      if (needsWindow && values.outcome === 'move_forward') checkWindow(values, context);
    });
export type DecisionInput = z.infer<ReturnType<typeof createDecisionSchema>>;

export const markSchema = z.object({
  score: z
    .string()
    .trim()
    .regex(/^\d{1,3}$/, 'Enter a whole number from 0 to 100.')
    .refine((value) => Number(value) <= 100, 'Enter a whole number from 0 to 100.'),
  reason,
});
export type MarkInput = z.infer<typeof markSchema>;

export const warningReviewSchema = z
  .object({ review: z.enum(WARNING_REVIEWS, 'Choose one.'), note: text })
  .refine(({ review, note }) => review !== 'concern' || note, {
    path: ['note'],
    message: 'Write a note when it is a concern.',
  });
export type WarningReviewInput = z.infer<typeof warningReviewSchema>;

export const helpReplySchema = z
  .object({
    action: z.enum(['approve', 'talk', 'arrange'], 'Choose what to do.'),
    reply: text,
    meeting_url: z.string().trim().max(500, 'Use 500 characters or fewer.'),
  })
  .superRefine(({ action, reply, meeting_url }, context) => {
    if (action === 'talk' && !reply) {
      context.addIssue({ code: 'custom', path: ['reply'], message: 'Write your reply.' });
    }
    if (action === 'arrange' && !z.url({ protocol: /^https$/ }).safeParse(meeting_url).success) {
      context.addIssue({
        code: 'custom',
        path: ['meeting_url'],
        message: 'Paste the full link of the meeting. It starts with https://',
      });
    }
  });
export type HelpReplyInput = z.infer<typeof helpReplySchema>;

const MAX_POINTS = 10;
export const toPoints = (lines: string) =>
  lines
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);

export const resumeQuestionSchema = z.object({
  body: z.string().trim().min(1, 'Write the question.').max(5000, 'Use 5,000 characters or fewer.'),
  follow_up: z.string().trim().min(1, 'Write a follow-up question.').max(1000, 'Use 1,000 characters or fewer.'),
  /** One point on each line. */
  expected_points: z
    .string()
    .refine((value) => toPoints(value).length <= MAX_POINTS, `Use ${MAX_POINTS} points or fewer.`)
    .refine(
      (value) => toPoints(value).every((point) => point.length <= 500),
      'Use 500 characters or fewer in a point.',
    ),
});
export type ResumeQuestionInput = z.infer<typeof resumeQuestionSchema>;

export const noteSchema = z.object({
  body: z.string().trim().min(1, 'Write a note.').max(5000, 'Use 5,000 characters or fewer.'),
});
export type NoteInput = z.infer<typeof noteSchema>;

export const ratingsSchema = z.object({
  ratings: z.array(
    z.object({ skill_id: z.string(), value: z.string().regex(/^[1-5]$/, 'Choose a rating.'), note: text }),
  ),
});
export type RatingsInput = z.infer<typeof ratingsSchema>;
