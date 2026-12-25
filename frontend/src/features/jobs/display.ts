import type { SelectOption } from '@/components/selectBox';

import type { EmploymentType, JobStatus } from './types';

export const EMPLOYMENT_TYPE_LABELS: Record<EmploymentType, string> = {
  full_time: 'Full-time',
  part_time: 'Part-time',
  contract: 'Contract',
  internship: 'Internship',
};

export const employmentTypeLabel = (type: EmploymentType | null): string => (type ? EMPLOYMENT_TYPE_LABELS[type] : '');

export const EMPLOYMENT_TYPE_OPTIONS: SelectOption[] = [
  { value: '', label: 'Not set' },
  ...(Object.keys(EMPLOYMENT_TYPE_LABELS) as EmploymentType[]).map((value) => ({
    value,
    label: EMPLOYMENT_TYPE_LABELS[value],
  })),
];

export const JOB_STATUS_LABELS: Record<JobStatus, string> = {
  draft: 'Draft',
  active: 'Active',
  closed: 'Closed',
};

/** "2–5 years", "2+ years", "Up to 5 years", or "" when neither is set. */
export function describeExperience(min: number | null, max: number | null): string {
  if (min === null && max === null) return '';
  if (min !== null && max !== null) return `${min}–${max} years`;
  if (min !== null) return `${min}+ years`;
  return `Up to ${max} years`;
}
