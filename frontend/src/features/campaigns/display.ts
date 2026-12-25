import type { ComponentProps } from 'react';

import type { IllustrationName } from '@/components/illustration';
import type { PanelTone } from '@/components/panel';
import type { Badge } from '@/components/ui/badge';
import { ApiError } from '@/lib/api/errors';
import { formatDay } from '@/lib/formatDate';

import type {
  AskedBy,
  CampaignListItem,
  CampaignStatus,
  CandidateSource,
  DecisionOutcome,
  EmploymentType,
  QuestionType,
  Stage,
  StepKind,
} from './types';

type BadgeVariant = ComponentProps<typeof Badge>['variant'];

export const campaignStatusDisplay: Record<
  CampaignStatus,
  { label: string; variant: BadgeVariant; tone: PanelTone; illustration: IllustrationName }
> = {
  published: { label: 'Open', variant: 'success', tone: 'mint', illustration: 'field-it' },
  draft: { label: 'Draft', variant: 'secondary', tone: 'coral', illustration: 'field-commerce' },
  paused: { label: 'Paused', variant: 'warning', tone: 'sun', illustration: 'field-marketing' },
  closed: { label: 'Closed', variant: 'secondary', tone: 'muted', illustration: 'field-marketing' },
};

export const stageDisplay: Record<Stage, { label: string; variant: BadgeVariant }> = {
  applied: { label: 'Applied', variant: 'secondary' },
  test: { label: 'Test', variant: 'secondary' },
  interview: { label: 'Interview', variant: 'secondary' },
  selected: { label: 'Selected', variant: 'success' },
  rejected: { label: 'Rejected', variant: 'destructive' },
};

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

export const employmentLabels: Record<EmploymentType, string> = {
  full_time: 'Full time',
  part_time: 'Part time',
  contract: 'Contract',
  internship: 'Internship',
};

export const stepLabels: Record<StepKind, string> = { test: 'Test', interview: 'AI interview' };

export const questionTypeLabels: Record<QuestionType, string> = {
  choice: 'Multiple choice',
  written: 'Written',
  case: 'Case study',
  code: 'Code',
};

export const askedByLabels: Record<AskedBy, string> = { hr: 'HR', domain: 'Domain expert', manager: 'Manager' };

export const decisionLabels: Record<DecisionOutcome, string> = {
  move_forward: 'Moved forward',
  hold: 'Put on hold',
  end_hold: 'Hold ended',
  select: 'Selected',
  reject: 'Rejected',
};

export function datesText({ status, closes_on: closesOn }: Pick<CampaignListItem, 'status' | 'closes_on'>): string {
  if (status === 'draft') return 'Not published yet';
  if (status === 'paused') return 'Paused';
  if (!closesOn) return status === 'closed' ? 'Closed' : 'Open';
  return `${status === 'published' ? 'Open until' : 'Closed on'} ${formatDay(closesOn)}`;
}

export const scoreText = (total: number | null | undefined, hidden = false) =>
  hidden ? 'Hidden until rated' : total === null || total === undefined ? 'Not scored yet' : `${total} of 100`;

/** The message of any failed request, ready to show. */
export const errorText = (error: unknown) =>
  error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';

/** A list from the details of a refusal, such as `missing` of a 409. */
export function refusalData<T>(error: unknown): Partial<T> {
  return error instanceof ApiError && error.data && typeof error.data === 'object' ? (error.data as Partial<T>) : {};
}
