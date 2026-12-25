import * as z from 'zod';

import type {
  CandidateBulkInput,
  CandidateCreateInput,
  CandidateProfile,
  CandidateUpdateInput,
  ExperienceBand,
  FoundVia,
  NoticePeriod,
  Reading,
  ReadingFields,
} from './types';

/** The details that a resume fills in. */
export const RESUME_DETAILS = [
  'name',
  'email',
  'phone',
  'city',
  'experience_band',
  'current_role',
  'current_company',
  'linkedin_url',
  'portfolio_url',
] as const satisfies readonly (keyof ReadingFields)[];

const LINK = /^(https?:\/\/)?[^\s/]+\.[^\s/]+(\/\S*)?$/i;
const LINKEDIN = /linkedin\.com\/\S+/i;
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const MAX_LINK_LENGTH = 500;

type ResumeSource = Pick<CandidateInput, 'resume' | 'linkedin_url' | 'portfolio_url'>;

/** A profile link can stand in for the resume. */
export const hasResumeOrLink = ({ resume, linkedin_url, portfolio_url }: ResumeSource) =>
  !!resume || LINK.test(linkedin_url.trim()) || LINK.test(portfolio_url.trim());

/** The API accepts only links with a protocol. */
function toUrl(link: string): string {
  const text = link.trim();
  return !text || /^https?:\/\//i.test(text) ? text : `https://${text}`;
}

const text = (max: number) =>
  z
    .string()
    .trim()
    .max(max, `Use ${max.toLocaleString('en')} characters or fewer.`);
const link = (pattern: RegExp, error: string) =>
  z
    .string()
    .trim()
    .refine((value) => !value || pattern.test(value), { error })
    .refine((value) => toUrl(value).length <= MAX_LINK_LENGTH, { error: 'Use a shorter link.' });

const candidateFieldsSchema = z.object({
  job_id: z.string().min(1, 'Choose a position.'),
  /** The uploaded resume and what it says. Only its ID is sent. */
  resume: z.custom<Reading | null>(),
  linkedin_url: link(LINKEDIN, 'Enter a LinkedIn link, like linkedin.com/in/name.'),
  portfolio_url: link(LINK, 'Enter a full link, like github.com/name.'),
  name: text(200).min(1, 'Enter their full name.'),
  email: text(200).regex(EMAIL, 'Enter a full email, like name@example.com.'),
  phone: text(40),
  city: text(200),
  skills: z
    .array(z.object({ name: z.string(), from_resume: z.boolean() }))
    .max(40, 'Keep 40 skills or fewer.')
    .refine((skills) => skills.every(({ name }) => name.length <= 120), {
      error: 'Use 120 characters or fewer for each skill.',
    }),
  experience_band: z.string(),
  notice_period: z.string(),
  current_role: text(200),
  current_company: text(200),
  found_via: z.string(),
  team_note: text(2000),
  consent: z.boolean(),
});

export type CandidateInput = z.infer<typeof candidateFieldsSchema>;
export const candidateInputFields = candidateFieldsSchema.keyof().options;

const NO_EXPERIENCE = { code: 'custom' as const, path: ['experience_band'], message: 'Choose their experience.' };
const NO_SKILLS = { code: 'custom' as const, path: ['skills'], message: 'Add at least one skill.' };

function checkNewCandidate(values: CandidateInput, context: z.RefinementCtx) {
  if (!hasResumeOrLink(values)) {
    context.addIssue({ code: 'custom', path: ['resume'], message: 'Add the resume, or a profile link below.' });
  }
  if (!values.experience_band) context.addIssue(NO_EXPERIENCE);
  if (!values.skills.length) context.addIssue(NO_SKILLS);
}

export const newCandidateSchema = candidateFieldsSchema.superRefine((values, context) => {
  checkNewCandidate(values, context);
  if (!values.consent) {
    context.addIssue({ code: 'custom', path: ['consent'], message: 'Confirm this before you save.' });
  }
});

/** One of several resumes. The position and the consent are chosen once for all of them, so they are not checked. */
export const resumeDraftSchema = candidateFieldsSchema.extend({ job_id: z.string() }).superRefine(checkNewCandidate);

/** An imported candidate may have no experience or skills. They can stay empty, but not be cleared. */
export const editCandidateSchema = (original: CandidateInput) =>
  candidateFieldsSchema.superRefine((values, context) => {
    if (original.experience_band && !values.experience_band) context.addIssue(NO_EXPERIENCE);
    if (original.skills.length && !values.skills.length) context.addIssue(NO_SKILLS);
  });

export const BLANK_CANDIDATE: CandidateInput = {
  job_id: '',
  resume: null,
  linkedin_url: '',
  portfolio_url: '',
  name: '',
  email: '',
  phone: '',
  city: '',
  skills: [],
  experience_band: '',
  notice_period: '',
  current_role: '',
  current_company: '',
  found_via: '',
  team_note: '',
  consent: false,
};

/** What the resume says, as a form to check. */
export function toResumeDraft(reading: Reading): CandidateInput {
  const draft: CandidateInput = { ...BLANK_CANDIDATE, resume: reading };
  for (const name of RESUME_DETAILS) draft[name] = reading.fields?.[name] ?? '';
  draft.skills = (reading.fields?.skills ?? []).map((name) => ({ name, from_resume: true }));
  return draft;
}

export const toCandidateInput = (candidate: CandidateProfile): CandidateInput => ({
  job_id: candidate.job?.id ?? '',
  resume: null,
  linkedin_url: candidate.linkedin_url,
  portfolio_url: candidate.portfolio_url,
  name: candidate.name,
  email: candidate.email,
  phone: candidate.phone,
  city: candidate.city,
  skills: candidate.skills,
  experience_band: candidate.experience_band ?? '',
  notice_period: candidate.notice_period ?? '',
  current_role: candidate.current_role,
  current_company: candidate.current_company,
  found_via: candidate.found_via ?? '',
  team_note: candidate.team_note,
  // They agreed when they were added.
  consent: true,
});

// The selects offer only values of these types, and an empty one means "not set".
const toPersonFields = (values: CandidateInput) => ({
  linkedin_url: toUrl(values.linkedin_url),
  portfolio_url: toUrl(values.portfolio_url),
  name: values.name,
  email: values.email,
  phone: values.phone,
  city: values.city,
  experience_band: values.experience_band as ExperienceBand,
  current_role: values.current_role,
  current_company: values.current_company,
  notice_period: (values.notice_period || null) as NoticePeriod | null,
  found_via: (values.found_via || null) as FoundVia | null,
  skills: values.skills.map(({ name, from_resume }) => ({ name, from_resume })),
  team_note: values.team_note,
});

const toFields = (values: CandidateInput) => ({ job_id: values.job_id, ...toPersonFields(values) });

/** One person of `POST /candidates/bulk`, which has one job for everyone. */
export const toBulkItem = (values: CandidateInput): CandidateBulkInput['items'][number] => ({
  ...toPersonFields(values),
  resume_reading_id: values.resume?.reading_id ?? null,
  // The file may be removed after its skills were added.
  skills: values.skills.map(({ name, from_resume }) => ({ name, from_resume: from_resume && !!values.resume })),
  consent: true,
});

export const toCreateInput = (values: CandidateInput): CandidateCreateInput => ({
  job_id: values.job_id,
  ...toBulkItem(values),
});

/** Only what changed, because that is all the API wants. */
export function toUpdateInput(values: CandidateInput, original: CandidateInput): CandidateUpdateInput {
  const before = toFields(original);
  const changed = Object.entries(toFields(values)).filter(
    ([name, value]) => JSON.stringify(value) !== JSON.stringify(before[name as keyof typeof before]),
  );
  return Object.fromEntries(changed);
}
