import type { EmploymentType } from '@/lib/employmentType';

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

export const JOB_STATUSES = ['active', 'draft', 'closed'] as const;
export type JobStatus = (typeof JOB_STATUSES)[number];

/** One position in the list, as the API answers it. */
export type JobListItem = {
  id: string;
  title: string;
  department: string;
  employment_type: EmploymentType | null;
  /** Years. */
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: JobStatus;
  skill_count: number;
  /** People in progress, from campaigns and added directly. */
  active_applications: number;
  created_at: string;
};

/** What the form for a new position holds. It has no API yet. */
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
