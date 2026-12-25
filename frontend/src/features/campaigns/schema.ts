// The limits are the backend's own: campaigns/schemas.py, jobs/schemas.py and candidates/schemas.py.
import * as z from 'zod';

import { CANDIDATE_SOURCES } from '@/lib/candidateStage';
import { EMPLOYMENT_TYPES } from '@/lib/employmentType';
import { emailField } from '@/lib/forms/emailField';
import { findDescriptionProblem } from '@/lib/jobDescription';

const text = (max: number) =>
  z
    .string()
    .trim()
    .max(max, `Use ${max.toLocaleString('en')} characters or fewer.`);
const required = (max: number, message: string) => text(max).min(1, message);

/** A number typed as text, where empty means "not set". */
const optionalNumber = (min: number, max: number, message = `Add a number from ${min} to ${max}.`) =>
  z
    .string()
    .trim()
    .refine((value) => !value || (Number(value) >= min && Number(value) <= max), message);
const wholeNumber = (min: number, max: number) =>
  z
    .string()
    .trim()
    .refine(
      (value) => /^\d+$/.test(value) && Number(value) >= min && Number(value) <= max,
      `Add a whole number from ${min} to ${max.toLocaleString('en')}.`,
    );

const jobRow = z
  .object({
    jobId: z.string(),
    /** Picked from Openings and not saved yet: its details are read only here. */
    isOpening: z.boolean(),
    canEdit: z.boolean(),
    title: text(255),
    description: text(20_000),
    department: text(100),
    employmentType: z.enum(['none', ...EMPLOYMENT_TYPES]),
    experienceMin: optionalNumber(0, 60),
    experienceMax: optionalNumber(0, 60),
    openings: wholeNumber(1, 100_000),
    isActive: z.boolean(),
  })
  .superRefine(({ isOpening, canEdit, title, description, experienceMin, experienceMax }, context) => {
    // A locked job cannot be corrected here, so it must not stop the rest.
    if (canEdit && !isOpening) {
      if (title.length < 2) {
        const message = title ? 'Use at least 2 characters.' : 'Add the job title.';
        context.addIssue({ code: 'custom', path: ['title'], message });
      }
      const problem = findDescriptionProblem(description);
      if (problem) context.addIssue({ code: 'custom', path: ['description'], message: problem });
    }
    if (experienceMin && experienceMax && Number(experienceMax) < Number(experienceMin)) {
      context.addIssue({ code: 'custom', path: ['experienceMax'], message: 'Use the same years or more.' });
    }
  });

/** Values with commas between them. */
export const splitList = (value: string) => [
  ...new Set(
    value
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean),
  ),
];
const listField = text(4000).refine((value) => {
  const items = splitList(value);
  return items.length <= 30 && items.every((item) => item.length <= 120);
}, 'Add up to 30, each of 120 characters or fewer.');
const year = optionalNumber(1950, 2100, 'Add a year from 1950 to 2100.').refine(
  (value) => !value || /^\d{4}$/.test(value),
  'Add a year with four digits.',
);

export const rulesSchema = z
  .object({
    degrees: listField,
    locations: listField,
    yearFrom: year,
    yearTo: year,
    minMarks: optionalNumber(0, 100).refine((v) => /^\d*(\.\d{1,2})?$/.test(v), 'Use up to 2 decimals.'),
    minExperience: optionalNumber(0, 60).refine((v) => /^\d*(\.\d)?$/.test(v), 'Use up to 1 decimal.'),
  })
  .superRefine(({ yearFrom, yearTo }, context) => {
    if (yearFrom && yearTo && Number(yearTo) < Number(yearFrom)) {
      context.addIssue({ code: 'custom', path: ['yearTo'], message: 'Choose the same year or a later one.' });
    }
  });
export type RulesFormInput = z.infer<typeof rulesSchema>;

export const detailsSchema = z
  .object({
    name: required(120, 'Add the campaign name.'),
    description: text(20_000),
    opensOn: z.string().min(1, 'Choose the opening date.'),
    closesOn: z.string().min(1, 'Choose the closing date.'),
    jobs: z.array(jobRow).min(1, 'Add at least one job.').max(20, 'A campaign can have 20 jobs at most.'),
    registrationEnabled: z.boolean(),
    rules: rulesSchema,
  })
  .superRefine(({ opensOn, closesOn }, context) => {
    if (opensOn && closesOn && closesOn < opensOn) {
      context.addIssue({ code: 'custom', path: ['closesOn'], message: 'Choose a date after the opening date.' });
    }
  });
export type DetailsInput = z.infer<typeof detailsSchema>;

export const skillsSchema = z.object({
  skills: z
    .array(
      z.object({
        skillId: z.string(),
        name: required(120, 'Name the skill.'),
        need: z.enum(['required', 'preferred']),
        weight: wholeNumber(0, 100),
      }),
    )
    .max(20, 'A job can have 20 skills at most.'),
});
export type SkillsInput = z.infer<typeof skillsSchema>;

const stepRow = z.object({
  isOn: z.boolean(),
  skillIds: z.array(z.string()),
  minutes: z.string(),
  weight: z.string(),
  passMark: z.string(),
});
export const stepsSchema = z.object({ test: stepRow, interview: stepRow }).superRefine((values, context) => {
  const add = (path: string[], message: string) => context.addIssue({ code: 'custom', path, message });
  if (!values.test.isOn && !values.interview.isOn) add(['interview', 'isOn'], 'Keep at least one step.');
  for (const kind of ['test', 'interview'] as const) {
    const step = values[kind];
    if (!step.isOn) continue;
    for (const [field, min, max] of [
      ['minutes', 5, 90],
      ['weight', 0, 100],
      ['passMark', 0, 100],
    ] as const) {
      const value = step[field].trim();
      if (!/^\d+$/.test(value) || Number(value) < min || Number(value) > max) {
        add([kind, field], `Add a whole number from ${min} to ${max}.`);
      }
    }
  }
});
export type StepsInput = z.infer<typeof stepsSchema>;

export const testQuestionSchema = z
  .object({
    type: z.enum(['choice', 'written', 'case']),
    skillId: z.string().min(1, 'Choose a skill.'),
    body: required(5000, 'Write the question.'),
    marks: wholeNumber(1, 100),
    options: z.array(z.object({ text: z.string().trim().max(500, 'Use 500 characters or fewer.') })),
    correct: z.string(),
    expected: z.string().max(5000, 'Use 5,000 characters or fewer.'),
  })
  .superRefine(({ type, options, correct, expected }, context) => {
    const add = (path: (string | number)[], message: string) => context.addIssue({ code: 'custom', path, message });
    if (expected.split('\n').filter((line) => line.trim()).length > 10) add(['expected'], 'Add 10 points at most.');
    if (type !== 'choice') return;
    const seen = new Set<string>();
    options.forEach((option, index) => {
      const value = option.text.trim().toLowerCase();
      if (!value) add(['options', index, 'text'], 'Write the answer or remove it.');
      else if (seen.has(value)) add(['options', index, 'text'], 'Each answer must be different.');
      seen.add(value);
    });
    if (!correct) add(['correct'], 'Choose the right answer.');
  });
export type TestQuestionFormInput = z.infer<typeof testQuestionSchema>;

export const interviewQuestionSchema = z.object({
  skillId: z.string().min(1, 'Choose a skill.'),
  askedBy: z.enum(['hr', 'domain', 'manager']),
  body: required(5000, 'Write the question.'),
  followUp: text(1000),
});
export type InterviewQuestionFormInput = z.infer<typeof interviewQuestionSchema>;

export const personSchema = z.object({
  jobId: z.string().min(1, 'Choose a job.'),
  name: required(200, 'Add a full name.'),
  email: emailField('Add an email.'),
  phone: text(40),
  degree: text(120),
  year: year,
  marks: optionalNumber(0, 100),
  experience: optionalNumber(0, 60),
  location: text(120),
  source: z.enum(CANDIDATE_SOURCES),
});
export type PersonInput = z.infer<typeof personSchema>;

type AddIssue = (path: string, message: string) => void;

/** A date and time as the browser's `datetime-local` input gives it, in the reader's own time zone. */
const windowFields = { startsAt: z.string(), endsAt: z.string() };
function checkWindow({ startsAt, endsAt }: { startsAt: string; endsAt: string }, add: AddIssue) {
  if (!startsAt) add('startsAt', 'Choose when it opens.');
  if (!endsAt) add('endsAt', 'Choose when it closes.');
  else if (new Date(endsAt).getTime() <= Date.now()) add('endsAt', 'Choose a time in the future.');
  else if (startsAt) {
    const length = new Date(endsAt).getTime() - new Date(startsAt).getTime();
    if (length <= 0) add('endsAt', 'Choose a time after it opens.');
    else if (length > 60 * 24 * 60 * 60 * 1000) add('endsAt', 'Choose at most 60 days after it opens.');
  }
}

const reason = text(2000).min(5, 'Write at least 5 characters. The candidate never sees it.');
/** Empty: the server sends its standard text. */
const message = text(5000);

export const decisionSchema = z
  .object({
    needsReason: z.boolean(),
    needsWindow: z.boolean(),
    reason: text(2000),
    message,
    ...windowFields,
  })
  .superRefine((values, context) => {
    const add: AddIssue = (path, text) => context.addIssue({ code: 'custom', path: [path], message: text });
    if (values.needsReason && values.reason.length < 5) {
      add('reason', 'Write at least 5 characters. The candidate never sees it.');
    }
    if (values.needsWindow) checkWindow(values, add);
  });
export type DecisionFormInput = z.infer<typeof decisionSchema>;

export const bulkSchema = z
  .object({ action: z.enum(['move_forward', 'hold', 'reject']), hasWindow: z.boolean(), reason, ...windowFields })
  .superRefine((values, context) => {
    if (values.action !== 'move_forward' || !values.hasWindow) return;
    checkWindow(values, (path, text) => context.addIssue({ code: 'custom', path: [path], message: text }));
  });
export type BulkFormInput = z.infer<typeof bulkSchema>;

export const windowSchema = z
  .object({ ...windowFields, notify: z.boolean(), message })
  .superRefine((values, context) =>
    checkWindow(values, (path, text) => context.addIssue({ code: 'custom', path: [path], message: text })),
  );
export type WindowFormInput = z.infer<typeof windowSchema>;

export const secondTrySchema = z
  .object({ needsWindow: z.boolean(), ...windowFields })
  .superRefine((values, context) => {
    if (!values.needsWindow) return;
    checkWindow(values, (path, text) => context.addIssue({ code: 'custom', path: [path], message: text }));
  });
export type SecondTryInput = z.infer<typeof secondTrySchema>;

export const reasonSchema = z.object({ reason });
export type ReasonInput = z.infer<typeof reasonSchema>;

export const markSchema = z.object({ score: wholeNumber(0, 100), reason });
export type MarkInput = z.infer<typeof markSchema>;

export const noteSchema = z.object({ body: required(5000, 'Write the note.') });
export type NoteInput = z.infer<typeof noteSchema>;

export const warningReviewSchema = z
  .object({
    review: z.enum(['', 'concern', 'no_problem', 'not_sure']).refine((value): boolean => !!value, 'Choose one.'),
    note: text(2000),
  })
  .refine(({ review, note }) => review !== 'concern' || !!note, {
    path: ['note'],
    message: 'Say what worries you.',
  });
export type WarningReviewInput = z.infer<typeof warningReviewSchema>;

export const ratingsSchema = z.object({
  ratings: z.array(
    z.object({
      skillId: z.string(),
      value: z.string().min(1, 'Choose 1 to 5.'),
      note: text(2000),
    }),
  ),
});
export type RatingsInput = z.infer<typeof ratingsSchema>;

export const helpReplySchema = z
  .object({ action: z.enum(['approve', 'talk', 'arrange']), reply: text(2000), meetingUrl: text(500) })
  .superRefine(({ action, reply, meetingUrl }, context) => {
    const add: AddIssue = (path, text) => context.addIssue({ code: 'custom', path: [path], message: text });
    if (action === 'talk' && !reply) add('reply', 'Write your answer.');
    if (action !== 'arrange') return;
    if (!/^https:\/\/[^\s/]+\S*$/.test(meetingUrl)) add('meetingUrl', 'Add a link that starts with https://.');
  });
export type HelpReplyInput = z.infer<typeof helpReplySchema>;
