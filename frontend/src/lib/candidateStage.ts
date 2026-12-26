import type { ComponentProps } from 'react';

import type { Badge } from '@/components/ui/badge';
import { labelOf } from '@/lib/labelOf';

/** Where a person is in the hiring flow, in order. These are the API's own values. */
export const STAGES = [
  'applied',
  'test',
  'interview',
  'work_task',
  'group_discussion',
  'selected',
  'rejected',
] as const;
export type Stage = (typeof STAGES)[number];

/** One label and badge for each stage, so every screen shows it the same way. */
export const stageDisplay: Record<Stage, { label: string; variant: ComponentProps<typeof Badge>['variant'] }> = {
  applied: { label: 'Applied', variant: 'secondary' },
  test: { label: 'Test', variant: 'secondary' },
  interview: { label: 'Interview', variant: 'secondary' },
  work_task: { label: 'Work task', variant: 'secondary' },
  group_discussion: { label: 'Group discussion', variant: 'secondary' },
  selected: { label: 'Selected', variant: 'success' },
  rejected: { label: 'Rejected', variant: 'destructive' },
};

export const CANDIDATE_SOURCES = [
  'HR_MANUAL',
  'PUBLIC_LINK',
  'CSV_IMPORT',
  'REFERRAL',
  'LINKEDIN',
  'JOB_PORTAL',
  'ATS_IMPORT',
  'OTHER',
] as const;
export type CandidateSource = (typeof CANDIDATE_SOURCES)[number];
export type CandidateType = 'NORMAL' | 'CAMPAIGN';

export const sourceLabels: Record<CandidateSource, string> = {
  PUBLIC_LINK: 'Public link',
  HR_MANUAL: 'HR manual',
  CSV_IMPORT: 'CSV import',
  REFERRAL: 'Referral',
  LINKEDIN: 'LinkedIn',
  JOB_PORTAL: 'Job portal',
  ATS_IMPORT: 'ATS import',
  OTHER: 'Other',
};

type StageLook = (typeof stageDisplay)[Stage];
const knownStages: Partial<Record<string, StageLook>> = stageDisplay;

/** Use this for a stage from the API: one that this app does not know yet still gets a label. */
export const getStageDisplay = (stage: string): StageLook =>
  knownStages[stage] ?? { label: labelOf({}, stage), variant: 'secondary' };
