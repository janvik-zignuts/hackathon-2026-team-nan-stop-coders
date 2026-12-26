import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';

import type { UploadRow } from './types';

/** "Public link" and "Uploaded list" say how someone came in by themselves, so they are not for adding by hand. */
export const HAND_SOURCES = ['HR_MANUAL', 'REFERRAL', 'LINKEDIN', 'JOB_PORTAL', 'OTHER'] as const;

const optionalText = (max: number) => z.string().trim().max(max, `Use ${max} characters or fewer.`);

const optionalNumber = (pattern: RegExp, min: number, max: number, message: string) =>
  z
    .string()
    .trim()
    .refine((value) => !value || (pattern.test(value) && Number(value) >= min && Number(value) <= max), message);

const DECIMAL = /^\d{1,9}(\.\d{1,9})?$/;

export const addPersonSchema = z.object({
  name: z.string().trim().min(1, 'Enter the full name.').max(200, 'Use 200 characters or fewer.'),
  email: emailField('Enter the email.'),
  job_id: z.string().min(1, 'Choose a position.'),
  source: z.enum(HAND_SOURCES),
  phone: optionalText(40),
  degree: optionalText(200),
  year: optionalNumber(/^\d{4}$/, 1950, 2100, 'Enter a year from 1950 to 2100.'),
  marks: optionalNumber(DECIMAL, 0, 100, 'Enter a percent from 0 to 100, such as 78.5.'),
  experience: optionalNumber(DECIMAL, 0, 60, 'Enter years from 0 to 60, such as 2.5.'),
  location: optionalText(200),
}) satisfies z.ZodType<UploadRow & { job_id: string }>;

export type AddPersonInput = z.infer<typeof addPersonSchema>;
export const addPersonFields = addPersonSchema.keyof().options;

const MAX_WINDOW_MS = 60 * 24 * 60 * 60_000;

/** `starts_at` and `ends_at` are local times of a date and time field, such as "2026-12-27T10:00". */
export const bulkDecisionSchema = (needsTime: boolean) =>
  z
    .object({
      reason: z.string().trim().min(5, 'Write at least 5 characters.').max(2000, 'Use 2,000 characters or fewer.'),
      starts_at: z.string(),
      ends_at: z.string(),
    })
    .superRefine(({ starts_at, ends_at }, context) => {
      if (!needsTime) return;
      const fail = (path: 'starts_at' | 'ends_at', message: string) =>
        context.addIssue({ code: 'custom', path: [path], message });
      const start = Date.parse(starts_at);
      const end = Date.parse(ends_at);
      if (Number.isNaN(start)) fail('starts_at', 'Choose the first day and time.');
      if (Number.isNaN(end)) fail('ends_at', 'Choose the last day and time.');
      else if (end <= Date.now()) fail('ends_at', 'Choose a time in the future.');
      else if (end <= start) fail('ends_at', 'Choose a time after the start.');
      else if (end - start > MAX_WINDOW_MS) fail('ends_at', 'Choose a time at most 60 days after the start.');
    });

export type BulkDecisionForm = z.infer<ReturnType<typeof bulkDecisionSchema>>;
