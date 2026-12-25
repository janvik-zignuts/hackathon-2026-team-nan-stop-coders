// The limits are the backend's own: candidate_portal/schemas.py and router.py.
import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';

import { HELP_TYPES, type FormField } from './types';

export const MAX_RESUME_BYTES = 5 * 1024 * 1024;
export const RESUME_NAME = /\.(pdf|docx)$/i;

const PHONE_CHARACTERS = /^[0-9+\-() .]*$/;

/** Asks only for what the campaign asks for. */
export const applySchema = (fields: readonly FormField[]) =>
  z
    .object({
      jobId: z.string().min(1, 'Choose a job.'),
      name: z.string().trim().min(1, 'Please enter your name.').max(200, 'Use 200 characters or fewer.'),
      email: emailField('Add your email.'),
      phone: z
        .string()
        .trim()
        .max(40, 'Use 40 characters or fewer.')
        .refine(
          (value) => PHONE_CHARACTERS.test(value) && value.replace(/\D/g, '').length >= 7,
          'Please enter a phone number, such as +91 98765 43210.',
        ),
      degree: z.string().trim().max(200, 'Use 200 characters or fewer.'),
      graduationYear: z.string().trim(),
      marks: z.string().trim(),
      experience: z.string().trim(),
      location: z.string().trim().max(200, 'Use 200 characters or fewer.'),
      resume: z.file().nullable(),
      agreed: z.boolean().refine(Boolean, 'Tick this box to apply.'),
    })
    .superRefine((values, context) => {
      const add = (path: string, message: string) => context.addIssue({ code: 'custom', path: [path], message });
      const isBetween = (value: string, min: number, max: number) =>
        value !== '' && Number(value) >= min && Number(value) <= max;
      if (fields.includes('degree') && !values.degree) add('degree', 'Add your degree.');
      if (fields.includes('location') && !values.location) add('location', 'Add your city.');
      if (
        fields.includes('graduation_year') &&
        !(/^\d{4}$/.test(values.graduationYear) && isBetween(values.graduationYear, 1950, 2100))
      ) {
        add('graduationYear', 'Add the year, such as 2026.');
      }
      if (fields.includes('marks_percent') && !isBetween(values.marks, 0, 100)) {
        add('marks', 'Add a number from 0 to 100.');
      }
      if (fields.includes('experience_years') && !isBetween(values.experience, 0, 60)) {
        add('experience', 'Add a number from 0 to 60.');
      }
    });
export type ApplyInput = z.infer<ReturnType<typeof applySchema>>;

export const linkSchema = z.object({ email: emailField('Add your email.') });
export type LinkInput = z.infer<typeof linkSchema>;

export const newTimeSchema = z.object({
  text: z.string().trim().min(1, 'Say which times work for you.').max(2000, 'Use 2,000 characters or fewer.'),
});
export type NewTimeInput = z.infer<typeof newTimeSchema>;

export const helpSchema = z.object({
  type: z.enum(['', ...HELP_TYPES]).refine((value): boolean => value !== '', 'Choose what you need.'),
  note: z.string().trim().max(2000, 'Use 2,000 characters or fewer.'),
});
export type HelpInput = z.infer<typeof helpSchema>;

export const explanationsSchema = z.object({
  items: z.array(z.object({ warningId: z.string(), text: z.string().trim().max(300, 'Use 300 characters or fewer.') })),
});
export type ExplanationsInput = z.infer<typeof explanationsSchema>;
