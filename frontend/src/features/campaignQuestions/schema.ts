import * as z from 'zod';

import { INTERVIEWER_ROLES } from '@/lib/interviewerRole';

import {
  DEFAULT_FOLLOW_UP,
  MAX_ANSWER_SECONDS,
  MAX_BODY,
  MAX_FOLLOW_UP,
  MAX_HIDDEN_TESTS,
  MAX_MARKS,
  MAX_OPTIONS,
  MAX_POINTS,
  MAX_SAMPLE_TESTS,
  MAX_SHORT_TEXT,
  MAX_STARTER,
  MAX_TEST_TEXT,
  MIN_ANSWER_SECONDS,
  MIN_OPTIONS,
} from './limits';
import {
  CODE_LANGUAGES,
  DIFFICULTIES,
  QUESTION_TYPES,
  type CodeContent,
  type InterviewQuestion,
  type InterviewQuestionBody,
  type TestQuestion,
  type TestQuestionBody,
} from './types';

const atMost = (max: number) => `Use ${max.toLocaleString('en')} characters or fewer.`;

const bodyField = z.string().trim().min(1, 'Write the question.').max(MAX_BODY, atMost(MAX_BODY));
const skillField = z.string().min(1, 'Choose a skill.');
/** Rows left empty are not sent. */
const pointsField = z
  .array(z.object({ text: z.string().trim().max(MAX_SHORT_TEXT, atMost(MAX_SHORT_TEXT)) }))
  .max(MAX_POINTS, `Keep ${MAX_POINTS} points or fewer.`);

// Spaces and line breaks matter in code, so nothing here is trimmed.
const starterField = z.string().max(MAX_STARTER, atMost(MAX_STARTER));
const checkField = z.object({
  input: z.string().max(MAX_TEST_TEXT, atMost(MAX_TEST_TEXT)),
  output: z.string().max(MAX_TEST_TEXT, atMost(MAX_TEST_TEXT)),
});

const testQuestionObject = z.object({
  type: z.enum(QUESTION_TYPES, 'Choose a kind of question.'),
  skill_id: skillField,
  body: bodyField,
  marks: z
    .string()
    .trim()
    .refine((value) => /^\d+$/.test(value) && Number(value) >= 1 && Number(value) <= MAX_MARKS, {
      message: `Enter a whole number from 1 to ${MAX_MARKS}.`,
    }),
  options: z.array(z.object({ text: z.string().trim(), isCorrect: z.boolean() })),
  expected_points: pointsField,
  code: z.object({
    languages: z.array(z.enum(CODE_LANGUAGES)),
    starter: z.object({ python: z.string(), javascript: z.string(), java: z.string(), cpp: z.string() }),
    sample_tests: z.array(z.object({ input: z.string(), output: z.string() })),
    hidden_tests: z.array(z.object({ input: z.string(), output: z.string() })),
  }),
});

type Values = z.output<typeof testQuestionObject>;
type Report = (path: (string | number)[], message: string) => void;

function checkChoice({ options }: Values, report: Report) {
  if (options.length < MIN_OPTIONS) report(['options'], `Add at least ${MIN_OPTIONS} options.`);
  else if (options.length > MAX_OPTIONS) report(['options'], `Keep ${MAX_OPTIONS} options or fewer.`);
  else if (!options.some(({ isCorrect }) => isCorrect)) report(['options'], 'Choose the correct answer.');

  options.forEach(({ text }, index) => {
    const path = ['options', index, 'text'];
    if (!text) report(path, 'Write this option, or remove it.');
    else if (text.length > MAX_SHORT_TEXT) report(path, atMost(MAX_SHORT_TEXT));
    else if (options.findIndex((option) => option.text === text) < index) {
      report(path, 'Another option says the same.');
    }
  });
}

function checkCode({ code }: Values, report: Report) {
  if (!code.languages.length) report(['code', 'languages'], 'Choose at least one language.');
  for (const language of code.languages) {
    const result = starterField.safeParse(code.starter[language]);
    if (!result.success) report(['code', 'starter', language], result.error.issues[0].message);
  }
  const lists = [
    { name: 'sample_tests', max: MAX_SAMPLE_TESTS },
    { name: 'hidden_tests', max: MAX_HIDDEN_TESTS },
  ] as const;
  for (const { name, max } of lists) {
    const checks = code[name];
    if (!checks.length) report(['code', name], 'Add at least one check.');
    if (checks.length > max) report(['code', name], `Keep ${max} checks or fewer.`);
    checks.forEach((check, index) => {
      const result = checkField.safeParse(check);
      for (const issue of result.error?.issues ?? []) {
        report(['code', name, index, ...issue.path.map(String)], issue.message);
      }
    });
  }
}

/** The form keeps the answers of every kind of question, so only those of the chosen kind are checked. */
export const testQuestionSchema = testQuestionObject.superRefine((values, context) => {
  const report: Report = (path, message) => context.addIssue({ code: 'custom', path, message });
  if (values.type === 'choice') checkChoice(values, report);
  if (values.type === 'code') checkCode(values, report);
});

export type TestQuestionInput = z.infer<typeof testQuestionSchema>;
export const testQuestionFields = testQuestionObject.keyof().options;

const toRows = (points: readonly string[] = []) => points.map((text) => ({ text }));
const fromRows = (rows: { text: string }[]) => rows.map(({ text }) => text.trim()).filter(Boolean);

export const toTestQuestionInput = (question: TestQuestion | null): TestQuestionInput => ({
  type: question?.type ?? 'choice',
  skill_id: question?.skill_id ?? '',
  body: question?.body ?? '',
  marks: String(question?.marks ?? 5),
  options: question?.options.length
    ? question.options.map((text, index) => ({ text, isCorrect: index === question.correct_option }))
    : [
        { text: '', isCorrect: false },
        { text: '', isCorrect: false },
      ],
  expected_points: toRows(question?.expected_points),
  code: {
    languages: question?.code ? CODE_LANGUAGES.filter((name) => question.code?.starter[name] !== undefined) : [],
    starter: {
      python: question?.code?.starter.python ?? '',
      javascript: question?.code?.starter.javascript ?? '',
      java: question?.code?.starter.java ?? '',
      cpp: question?.code?.starter.cpp ?? '',
    },
    sample_tests: question?.code?.sample_tests ?? [{ input: '', output: '' }],
    hidden_tests: question?.code?.hidden_tests ?? [{ input: '', output: '' }],
  },
});

const toCodeContent = ({ languages, starter, sample_tests, hidden_tests }: TestQuestionInput['code']): CodeContent => ({
  // Always in the same order, so that an unchanged question compares as equal.
  starter: Object.fromEntries(
    CODE_LANGUAGES.filter((name) => languages.includes(name)).map((name) => [name, starter[name]]),
  ),
  sample_tests: sample_tests.map(({ input, output }) => ({ input, output })),
  hidden_tests: hidden_tests.map(({ input, output }) => ({ input, output })),
});

export function toTestQuestionBody(values: TestQuestionInput): TestQuestionBody {
  const { type, skill_id, body, marks, options, expected_points, code } = values;
  const shared = { type, skill_id, body, marks: Number(marks) };
  if (type === 'choice') {
    return {
      ...shared,
      options: options.map(({ text }) => text),
      correct_option: options.findIndex(({ isCorrect }) => isCorrect),
    };
  }
  return {
    ...shared,
    expected_points: fromRows(expected_points),
    ...(type === 'code' && { code: toCodeContent(code) }),
  };
}

export const interviewQuestionSchema = z.object({
  asked_by: z.enum(INTERVIEWER_ROLES, 'Choose who asks it.'),
  skill_id: skillField,
  body: bodyField,
  follow_up: z.string().trim().min(1, 'Write a follow-up question.').max(MAX_FOLLOW_UP, atMost(MAX_FOLLOW_UP)),
  expected_points: pointsField,
  difficulty: z.enum(DIFFICULTIES, 'Choose how hard it is.'),
  /** Empty: the standard time. */
  answer_seconds: z
    .string()
    .trim()
    .refine(
      (value) =>
        !value || (/^\d+$/.test(value) && Number(value) >= MIN_ANSWER_SECONDS && Number(value) <= MAX_ANSWER_SECONDS),
      { message: `Enter ${MIN_ANSWER_SECONDS} to ${MAX_ANSWER_SECONDS} seconds, or leave it empty.` },
    ),
});

export type InterviewQuestionInput = z.infer<typeof interviewQuestionSchema>;
export const interviewQuestionFields = interviewQuestionSchema.keyof().options;

export const toInterviewQuestionInput = (question: InterviewQuestion | null): InterviewQuestionInput => ({
  asked_by: question?.asked_by ?? 'hr',
  skill_id: question?.skill_id ?? '',
  body: question?.body ?? '',
  follow_up: question?.follow_up ?? DEFAULT_FOLLOW_UP,
  expected_points: toRows(question?.expected_points),
  difficulty: question?.difficulty ?? 'medium',
  answer_seconds: String(question?.answer_seconds ?? ''),
});

export const toInterviewQuestionBody = ({
  expected_points,
  answer_seconds,
  ...rest
}: InterviewQuestionInput): InterviewQuestionBody => ({
  ...rest,
  expected_points: fromRows(expected_points),
  answer_seconds: answer_seconds ? Number(answer_seconds) : null,
});

/** The fields of `next` that differ from `saved`. */
export const getChanges = <T extends object>(next: T, saved: T): Partial<T> =>
  Object.fromEntries(
    Object.entries(next).filter(([key, value]) => JSON.stringify(value) !== JSON.stringify(saved[key as keyof T])),
  ) as Partial<T>;

/** What to send for an edited test question. The correct answer always goes with the options it points into. */
export function getTestQuestionChanges(next: TestQuestionBody, saved: TestQuestionBody): Partial<TestQuestionBody> {
  const changes = getChanges(next, saved);
  return changes.options ? { ...changes, correct_option: next.correct_option } : changes;
}
