import { format, isBefore, parseISO, startOfToday } from 'date-fns';

import type { ApiError } from '@/lib/api/errors';

import type {
  Campaign,
  CampaignListItem,
  CampaignStatus,
  CandidateSource,
  EmploymentType,
  FileType,
  HiringStep,
  Interviewer,
  PositionStatus,
  Proof,
  StepKind,
  SubmitWay,
} from './types';

export const STATUS_DISPLAY: Record<
  CampaignStatus,
  { label: string; badge: 'secondary' | 'success' | 'warning'; tone: 'coral' | 'mint' | 'sun' | 'muted' }
> = {
  draft: { label: 'Draft', badge: 'secondary', tone: 'coral' },
  published: { label: 'Active', badge: 'success', tone: 'mint' },
  paused: { label: 'Paused', badge: 'warning', tone: 'sun' },
  closed: { label: 'Closed', badge: 'secondary', tone: 'muted' },
};

export const POSITION_STATUS: Record<PositionStatus, { label: string; badge: 'secondary' | 'success' }> = {
  active: { label: 'Taking new people', badge: 'success' },
  inactive: { label: 'Not taking new people', badge: 'secondary' },
};

export const STEP_LABELS: Record<StepKind, string> = {
  test: 'Online test',
  interview: 'AI interview',
  work_task: 'Work task',
  group_discussion: 'Group discussion',
};
export const STEP_ABOUT: Record<StepKind, string> = {
  test: 'Questions that people answer on their own, in the browser.',
  interview: 'A talk with an AI interviewer. It uses 1 credit when it starts.',
  work_task: 'People make something: a text, a file, a link or code.',
  group_discussion:
    'The candidate discusses one topic with 2 to 5 AI people. A short interview follows in the same call. It uses 1 credit when it starts.',
};
/** An interview that starts with a discussion with AI people is a group discussion for everyone who reads it. */
export const getStepLabel = ({ kind, interview_setup }: Pick<HiringStep, 'kind' | 'interview_setup'>) =>
  interview_setup?.group_discussion ? STEP_LABELS.group_discussion : STEP_LABELS[kind];
/** Candidates cannot take the other kinds yet, but they can be prepared. For a saved round, the API says it with `can_run`. */
export const RUNNABLE_KINDS: readonly StepKind[] = ['test', 'interview', 'work_task'];
export const PROOF_LABELS: Record<Proof, string> = {
  know: 'Knows it (online test)',
  explain: 'Explains it (AI interview)',
  make: 'Makes something (work task)',
};
export const SUBMIT_DISPLAY: Record<SubmitWay, { label: string; about: string }> = {
  text: { label: 'Text', about: 'People write in the browser. AI suggests the marks.' },
  file: { label: 'File', about: 'People upload one or more files.' },
  link: { label: 'Link', about: 'Such as a design. A person gives the marks, because AI cannot open links.' },
  code: { label: 'Code', about: 'People write and run code in the browser.' },
  project: { label: 'Project', about: 'Several files, with tests and a live preview.' },
};
export const FILE_TYPE_LABELS: Record<FileType, string> = {
  pdf: 'PDF',
  image: 'Pictures',
  document: 'Word',
  sheet: 'Excel and CSV',
};
export const KIT_LABELS: Record<string, string> = { frontend: 'Frontend', node: 'Node.js', python: 'Python' };
export const ROLE_LABELS: Record<Interviewer['role'], string> = {
  hr: 'HR',
  technical: 'Technical expert',
  domain: 'Job expert',
  manager: 'Manager',
  culture: 'Team and culture',
};

export const EMPLOYMENT_LABELS: Record<EmploymentType, string> = {
  full_time: 'Full-time',
  part_time: 'Part-time',
  contract: 'Contract',
  internship: 'Internship',
};

export const SOURCE_LABELS: Record<CandidateSource, string> = {
  HR_MANUAL: 'Added by your team',
  PUBLIC_LINK: 'Public link',
  CSV_IMPORT: 'File upload',
  REFERRAL: 'Referral',
  LINKEDIN: 'LinkedIn',
  JOB_PORTAL: 'Job portal',
  ATS_IMPORT: 'Other hiring system',
  OTHER: 'Other',
};

export const count = (value: number, one: string, many = `${one}s`) => `${value} ${value === 1 ? one : many}`;

export const getName = ({ name }: { name: string }) => name || 'Campaign without a name';
export const getTitle = ({ title }: { title: string }) => title || 'Opening without a title';

/** A day without a time, "2027-01-15", as "15 Jan 2027". It must not move to another timezone. */
export const formatDate = (day: string) => format(parseISO(day), 'd MMM yyyy');

/** "Open until 15 Jan 2027" */
export function describeDates({ status, opens_on, closes_on }: Pick<Campaign, 'status' | 'opens_on' | 'closes_on'>) {
  if (status === 'draft') return 'Not published yet';
  if (status === 'closed') return 'Hiring has ended';
  if (closes_on && isBefore(parseISO(closes_on), startOfToday()))
    return `Last day to apply was ${formatDate(closes_on)}`;
  if (opens_on && isBefore(startOfToday(), parseISO(opens_on))) return `Opens on ${formatDate(opens_on)}`;
  if (status === 'paused') return 'Nobody can apply while it is paused';
  return closes_on ? `Open until ${formatDate(closes_on)}` : 'Open';
}

const list = new Intl.ListFormat('en-GB', { type: 'conjunction' });
export const joinWords = (words: readonly string[]) => list.format(words);

/** "Backend developer, React developer and 2 more" */
export function describePositions({ jobs }: Pick<CampaignListItem, 'jobs'>): string {
  if (!jobs.length) return 'No positions yet';
  const names = jobs.map(getTitle);
  return joinWords(names.length > 3 ? [...names.slice(0, 2), `${names.length - 2} more`] : names);
}

export function describeSteps(steps: readonly HiringStep[]): string {
  if (!steps.length) return 'No rounds yet';
  const minutes = steps.reduce((sum, step) => sum + step.minutes, 0);
  return `${steps.map((step) => step.name || STEP_LABELS[step.kind]).join(', then ')}, ${minutes} min`;
}

export function describeExperience(min: number | null, max: number | null): string {
  if (min !== null && max !== null) return min === max ? `${min} years` : `${min} to ${max} years`;
  if (min !== null) return `${min} years or more`;
  return max !== null ? `Up to ${max} years` : '';
}

/** The API says "job" where the screens say "opening". A "job description" stays what it is. */
export const toOpeningWords = (text: string) =>
  text
    .replace(/\b(a) (?=jobs?\b(?! description))/gi, '$1n ')
    .replace(/\b(j)ob(s?)\b(?! description)/gi, (_match, first: string, plural: string) =>
      first === 'J' ? `Opening${plural}` : `opening${plural}`,
    );

/** The most exact message of an error, for a place without form fields. */
export const getErrorText = (error: Error): string => {
  const { fieldErrors = {} } = error as Partial<ApiError>;
  return toOpeningWords(Object.values(fieldErrors)[0] ?? error.message);
};
