import type { JobStatus } from './types';

export const jobStatusLabels: Record<JobStatus, string> = { active: 'Open', draft: 'Draft', closed: 'Closed' };

/** "2 to 5 years of experience", or null when the job does not say. */
export function experienceText(min: number | null, max: number | null): string | null {
  if (min === null && max === null) return null;
  if (max === null) return `${min} or more years of experience`;
  if (min === null) return `Up to ${max} years of experience`;
  return min === max ? `${min} years of experience` : `${min} to ${max} years of experience`;
}
