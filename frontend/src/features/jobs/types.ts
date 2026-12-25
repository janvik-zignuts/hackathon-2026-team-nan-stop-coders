export const JOB_FIELDS = [
  'it',
  'management',
  'law',
  'commerce',
  'marketing',
  'design',
  'engineering',
  'education',
  'healthcare',
] as const;

export type JobFieldCode = (typeof JOB_FIELDS)[number];

export type JobField = {
  code: JobFieldCode;
  name: string;
  /** Suggested for a new job in this field. */
  skills: string[];
  topics: string[];
};

export type JobStatus = 'open' | 'draft';

/** Shown to users as a "position". The backend calls it a campaign. */
export type Job = {
  id: string;
  title: string;
  field: JobFieldCode;
  experience: string;
  status: JobStatus;
  candidateCount: number;
  completedCount: number;
  /** null until a file is added. */
  descriptionFile: string | null;
  descriptionText: string;
  skills: string[];
};

/** What reading an uploaded job description found. */
export type DescriptionFile = { name: string; pages: number };
