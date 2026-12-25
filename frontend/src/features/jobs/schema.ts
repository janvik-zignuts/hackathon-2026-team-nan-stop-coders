import * as z from 'zod';

import { findDescriptionProblem } from '@/lib/jobDescription';

export const EMPLOYMENT_TYPES = ['full_time', 'part_time', 'contract', 'internship'] as const;
export const SKILL_NEEDS = ['required', 'preferred'] as const;
/** Every status an opening can be in. The create form only offers `draft` and `active`. */
export const JOB_STATUSES = ['draft', 'active', 'closed'] as const;

const toNumber = (value: string) => (value.trim() === '' ? undefined : Number(value));

/** Years, such as 2 or 2.5, or left empty. The API rounds to one decimal. */
function yearsField(max: number) {
  return z
    .string()
    .trim()
    .refine((value) => value === '' || /^\d{1,2}(\.\d+)?$/.test(value), {
      error: 'Enter a number of years, such as 2 or 2.5.',
    })
    .transform(toNumber)
    .refine((value) => value === undefined || value <= max, { error: `Use a number from 0 to ${max}.` });
}

const employmentTypeField = z.enum([...EMPLOYMENT_TYPES, '']).transform((value) => (value === '' ? undefined : value));

const jobSkillSchema = z.object({
  name: z.string().trim().min(1, 'Enter a skill name.').max(120, 'Use 120 characters or fewer.'),
  need: z.enum(SKILL_NEEDS).default('required'),
});

const skillsSchema = z
  .array(jobSkillSchema)
  .max(40, 'Keep 40 skills or fewer.')
  .superRefine((skills, context) => {
    const seen = new Set<string>();
    skills.forEach(({ name }, index) => {
      const key = name.trim().toLowerCase();
      if (seen.has(key)) {
        context.addIssue({ code: 'custom', path: [index, 'name'], message: 'Each skill can be added once.' });
      }
      seen.add(key);
    });
  });

const jobObjectSchema = z.object({
  title: z.string().trim().min(2, 'Use at least 2 characters.').max(255, 'Use 255 characters or fewer.'),
  description: z.string().trim().max(20_000, 'Use 20,000 characters or fewer.'),
  department: z.string().trim().max(100, 'Use 100 characters or fewer.'),
  employment_type: employmentTypeField,
  experience_min: yearsField(60),
  experience_max: yearsField(60),
  openings: z
    .string()
    .trim()
    .refine((value) => /^\d{1,6}$/.test(value), { error: 'Enter a whole number of openings.' })
    .transform(Number)
    .refine((value) => value >= 1 && value <= 100_000, { error: 'Use a number from 1 to 100,000.' }),
  /** Every value is offered on the form only once the opening already exists; see `jobForm.tsx`. */
  status: z.enum(JOB_STATUSES),
  skills: skillsSchema,
});

type Experience = { experience_min?: number; experience_max?: number };
function checkExperience({ experience_min, experience_max }: Experience, context: z.RefinementCtx) {
  if (experience_min !== undefined && experience_max !== undefined && experience_max < experience_min) {
    context.addIssue({
      code: 'custom',
      path: ['experience_max'],
      message: 'Use a number at least as large as the minimum.',
    });
  }
}

/** For a locked opening, which keeps its description, also a short one from before the word rule. */
export const jobSchema = jobObjectSchema.superRefine(checkExperience);
/** For an opening whose details can change. The rule is on the field, so it shows together with every other error. */
export const editableJobSchema = jobObjectSchema
  .extend({
    description: jobObjectSchema.shape.description.superRefine((text, context) => {
      const message = findDescriptionProblem(text);
      if (message) context.addIssue({ code: 'custom', message });
    }),
  })
  .superRefine(checkExperience);

/** What the form holds while typing: every number is still text. */
export type JobInput = z.input<typeof jobSchema>;
/** What `handleSubmit` passes to `onSubmit`: numbers are parsed, and empty optional fields are `undefined`. */
export type JobOutput = z.output<typeof jobSchema>;
export const jobInputFields = jobObjectSchema.keyof().options;
