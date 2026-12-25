import * as z from 'zod';

import { PROBLEM_LEVELS } from './types';

export const codingTestSchema = z.object({
  name: z.string().trim().min(1, 'Enter a test name.').max(120, 'Use 120 characters or fewer.'),
  /** Strings because they come from selects. */
  limitMinutes: z.string().min(1, 'Choose a time limit.'),
  linkDays: z.string().min(1, 'Choose how long the link works.'),
  languages: z.array(z.string()).min(1, 'Choose at least one language.'),
  allowsExtraTime: z.boolean(),
  allowsHints: z.boolean(),
});

export type CodingTestInput = z.infer<typeof codingTestSchema>;
export const codingTestFields = codingTestSchema.keyof().options;

export const problemSchema = z.object({
  name: z.string().trim().min(1, 'Enter a problem name.').max(120, 'Use 120 characters or fewer.'),
  statement: z.string().trim().min(1, 'Write what the candidate reads.').max(5000, 'Use 5,000 characters or fewer.'),
  level: z.enum(PROBLEM_LEVELS),
  topic: z.string().min(1, 'Choose a topic.'),
  minutes: z.string().min(1, 'Choose a time.'),
  modelAnswer: z.string().trim().min(1, 'Write the model answer.').max(20_000, 'Use 20,000 characters or fewer.'),
  checks: z
    .array(
      z.object({
        input: z.string().trim().min(1, 'Enter the input.'),
        expected: z.string().trim().min(1, 'Enter the answer.'),
        isVisible: z.boolean(),
      }),
    )
    .min(1, 'Add at least one check.'),
});

export type ProblemInput = z.infer<typeof problemSchema>;
export const problemFields = problemSchema.keyof().options;
