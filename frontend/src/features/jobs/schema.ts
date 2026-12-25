import * as z from 'zod';

import { JOB_FIELDS } from './types';

export const EXPERIENCE_LEVELS = [
  '0 to 2 years',
  '1 to 3 years',
  '2 to 4 years',
  '3 to 5 years',
  '5 years or more',
] as const;

/** A draft needs only a title. */
export const jobDraftSchema = z.object({
  title: z.string().trim().min(1, 'Enter the position title.').max(200, 'Use 200 characters or fewer.'),
  field: z.enum(JOB_FIELDS),
  experience: z.enum(EXPERIENCE_LEVELS),
  descriptionFile: z.string().nullable(),
  descriptionText: z.string().trim().max(20_000, 'Use 20,000 characters or fewer.'),
  skills: z.array(z.string()),
});

export const jobSchema = jobDraftSchema.superRefine(({ descriptionFile, descriptionText, skills }, context) => {
  if (!descriptionFile && !descriptionText) {
    context.addIssue({
      code: 'custom',
      path: ['descriptionText'],
      message: 'Upload the job description or paste its text.',
    });
  }
  if (!skills.length) {
    context.addIssue({ code: 'custom', path: ['skills'], message: 'Keep at least one skill to assess.' });
  }
});

export type JobInput = z.infer<typeof jobSchema>;
export const jobInputFields = jobDraftSchema.keyof().options;
