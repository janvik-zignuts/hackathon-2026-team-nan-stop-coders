import * as z from 'zod';

import { INTERVIEWERS } from './types';

export const MIN_QUESTION_LENGTH = 10;

export const questionSchema = z.object({
  text: z
    .string()
    .trim()
    .min(MIN_QUESTION_LENGTH, `Write at least ${MIN_QUESTION_LENGTH} letters.`)
    .max(500, 'Use 500 characters or fewer.'),
  interviewer: z.enum(INTERVIEWERS),
  skill: z.string().min(1, 'Choose a skill.'),
  /** A string because it comes from a select. */
  minutes: z.string().min(1, 'Choose a time.'),
  goodAnswer: z.string().trim().min(1, 'Say what a good answer includes.').max(1000, 'Use 1,000 characters or fewer.'),
  hint: z.string().trim().max(500, 'Use 500 characters or fewer.'),
});

export type QuestionInput = z.infer<typeof questionSchema>;
export const questionFields = questionSchema.keyof().options;

export const roundSchema = z.object({
  name: z.string().trim().min(1, 'Enter a name.').max(60, 'Use 60 characters or fewer.'),
  description: z.string().trim().min(1, 'Say what happens in this round.').max(120, 'Use 120 characters or fewer.'),
  minutes: z.string().min(1, 'Choose a time.'),
});

export type RoundInput = z.infer<typeof roundSchema>;
