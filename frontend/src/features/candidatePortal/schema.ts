// The limits are the backend's own: candidate_portal/schemas.py and router.py.
import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';
import {
  MAX_FILE_LENGTH,
  MAX_PATH_LENGTH,
  MAX_PROJECT_FILES,
  MAX_PROJECT_LENGTH,
  pathProblem,
  type ProjectFile,
} from '@/lib/projectFiles';

import { CODE_LANGUAGES, HELP_TYPES, type FormField } from './types';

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

// The limits of a work task: work_tasks/constants.py, work_tasks/schemas.py and attempts/constants.py.
export const MAX_ANSWER_TEXT = 10_000;
export const MAX_CODE = 50_000;
export const MAX_OWN_INPUT = 5000;
export const MAX_WORK_FILE_BYTES = 10 * 1024 * 1024;

const isWebAddress = (value: string) =>
  /^https?:\/\/\S+$/i.test(value) && value.split('://')[1].split('/')[0].includes('.');

export const workSchema = z.object({
  text: z.string().max(MAX_ANSWER_TEXT, 'Use 10,000 characters or fewer.'),
  link: z
    .string()
    .trim()
    .max(2000, 'Use 2,000 characters or fewer.')
    .refine(
      (value) => value === '' || isWebAddress(value),
      'Please enter a full web address that starts with https://.',
    ),
  language: z.enum(CODE_LANGUAGES),
  code: z.string().max(MAX_CODE, 'Use 50,000 characters or fewer.'),
  project_files: z
    .array(z.object({ path: z.string().max(MAX_PATH_LENGTH), content: z.string().max(MAX_FILE_LENGTH) }))
    .max(MAX_PROJECT_FILES, `Use ${MAX_PROJECT_FILES} files or fewer.`)
    .refine(
      (files) => files.reduce((sum, { content }) => sum + content.length, 0) <= MAX_PROJECT_LENGTH,
      'The project is too large. Please make it smaller. It is not saved until then.',
    ),
});
export type WorkInput = z.infer<typeof workSchema>;

/** The name of a new file, which has to fit the files that are there. */
export const newFileSchema = (files: readonly ProjectFile[], kit: string) =>
  z.object({
    path: z
      .string()
      .trim()
      .superRefine((path, context) => {
        const message = pathProblem(path, files, kit);
        if (message) context.addIssue({ code: 'custom', message });
      }),
  });
export type NewFileInput = z.infer<ReturnType<typeof newFileSchema>>;
