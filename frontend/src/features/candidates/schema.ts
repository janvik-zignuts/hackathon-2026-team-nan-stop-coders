import * as z from 'zod';

export const EXPERIENCE_LEVELS = ['Less than 1 year', '1 to 2 years', '2 to 4 years', '5 years or more'];
export const NOTICE_PERIODS = ['Right away', '15 days', '30 days', '60 days', '90 days'];
export const SOURCES = ['Job site', 'Referral', 'Campus', 'Company website', 'Recruitment agency'];

const LINK = /^(https?:\/\/)?[^\s/]+\.[^\s/]+\/\S+$/i;
const LINKEDIN = /linkedin\.com\/\S+/i;

/** A profile link can stand in for the resume. */
export const hasResumeOrLink = ({ resumeFile, linkedin, site }: ResumeSource) =>
  !!resumeFile || LINK.test(linkedin.trim()) || LINK.test(site.trim());

type ResumeSource = { resumeFile: string | null; linkedin: string; site: string };

const optionalText = z.string().trim().max(200, 'Use 200 characters or fewer.');

const candidateFieldsSchema = z.object({
  job: z.string().min(1, 'Choose a position.'),
  resumeFile: z.string().nullable(),
  resumeDetails: z
    .object({
      name: z.string(),
      email: z.string(),
      phone: z.string(),
      city: z.string(),
      experience: z.string(),
      role: z.string(),
      company: z.string(),
    })
    .nullable(),
  linkedin: optionalText.refine((value) => !value || LINKEDIN.test(value), {
    error: 'Enter a LinkedIn link, like linkedin.com/in/name.',
  }),
  site: optionalText.refine((value) => !value || LINK.test(value), {
    error: 'Enter a full link, like github.com/name.',
  }),
  name: z.string().trim().min(1, 'Enter their full name.').max(200, 'Use 200 characters or fewer.'),
  email: z.email('Enter a full email, like name@example.com.').max(200, 'Use 200 characters or fewer.'),
  phone: optionalText,
  city: optionalText,
  skills: z.array(z.object({ name: z.string(), isFromResume: z.boolean() })).min(1, 'Add at least one skill.'),
  experience: z.string().min(1, 'Choose their experience.'),
  notice: z.string(),
  role: optionalText,
  company: optionalText,
  source: z.string(),
  note: z.string().trim().max(2000, 'Use 2,000 characters or fewer.'),
  hasAgreed: z.boolean().refine(Boolean, { error: 'Confirm this before you save.' }),
});

export const candidateSchema = candidateFieldsSchema.superRefine((values, context) => {
  if (!hasResumeOrLink(values)) {
    context.addIssue({
      code: 'custom',
      path: ['resumeFile'],
      message: 'Add the resume, or a profile link below.',
    });
  }
});

export type CandidateInput = z.infer<typeof candidateSchema>;
export const candidateInputFields = candidateFieldsSchema.keyof().options;
