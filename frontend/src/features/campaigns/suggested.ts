import type { JobSetup } from './types';

/** Whether AI (or the server's prepared template) wrote this job's setup, so a person has to check it. */
export const isSuggested = (job: JobSetup) =>
  job.suggestion_job?.status === 'done' || job.suggestions_simulated || job.skills.some((skill) => !!skill.reason);
