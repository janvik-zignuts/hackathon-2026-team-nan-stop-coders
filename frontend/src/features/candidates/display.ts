import { isToday } from 'date-fns';
import type { ComponentProps } from 'react';

import type { SelectOption } from '@/components/selectBox';
import type { Badge } from '@/components/ui/badge';
import { formatDay } from '@/lib/formatDate';

import type {
  CandidateListItem,
  CandidateProfile,
  CandidateSource,
  ExperienceBand,
  FoundVia,
  NoticePeriod,
} from './types';

export const EXPERIENCE_BAND_LABELS: Record<ExperienceBand, string> = {
  under_1: 'Less than 1 year',
  '1_to_2': '1 to 2 years',
  '2_to_4': '2 to 4 years',
  '5_plus': '5 years or more',
};

export const NOTICE_PERIOD_LABELS: Record<NoticePeriod, string> = {
  now: 'Right away',
  '15_days': '15 days',
  '30_days': '30 days',
  '60_days': '60 days',
  '90_days': '90 days',
};

export const FOUND_VIA_LABELS: Record<FoundVia, string> = {
  job_site: 'Job site',
  referral: 'Referral',
  campus: 'Campus',
  company_website: 'Company website',
  agency: 'Recruitment agency',
};

export const SOURCE_LABELS: Record<CandidateSource, string> = {
  HR_MANUAL: 'Manual',
  PUBLIC_LINK: 'Public link',
  CSV_IMPORT: 'CSV import',
  REFERRAL: 'Referral',
  LINKEDIN: 'LinkedIn',
  JOB_PORTAL: 'Job site',
  ATS_IMPORT: 'ATS import',
  OTHER: 'Other',
};

export const labelOptions = (labels: Record<string, string>): SelectOption[] =>
  Object.entries(labels).map(([value, label]) => ({ value, label }));

/** "Added today by Meera Joshi" or "Added on 25 Dec 2026". */
export const formatAdded = ({ created_at, added_by }: Pick<CandidateProfile, 'created_at' | 'added_by'>) =>
  `Added ${isToday(new Date(created_at)) ? 'today' : `on ${formatDay(created_at)}`}${added_by ? ` by ${added_by.name}` : ''}`;

export const getFirstName = (name: string) => name.trim().split(/\s+/)[0];

export const countCandidates = (count: number) => `${count} ${count === 1 ? 'candidate' : 'candidates'}`;

/** For focus after the content around the last action is replaced. */
export const focusOnMount = (node: HTMLElement | null) => node?.focus();

/** Closed without a decision. The API then refuses changes. */
export const isWithdrawn = ({ stage, is_closed }: Pick<CandidateListItem, 'stage' | 'is_closed'>) =>
  is_closed && stage !== 'selected' && stage !== 'rejected';

/** The status badge. A rejection wins over "on hold", which wins over every other stage. */
export function candidateStageDisplay(candidate: Pick<CandidateListItem, 'stage' | 'on_hold' | 'is_closed'>): {
  label: string;
  variant: ComponentProps<typeof Badge>['variant'];
} {
  const { stage, on_hold } = candidate;
  if (isWithdrawn(candidate)) return { label: 'Withdrawn', variant: 'secondary' };
  if (on_hold && stage !== 'rejected') return { label: 'On hold', variant: 'warning' };
  switch (stage) {
    case 'applied':
      return { label: 'Added', variant: 'secondary' };
    case 'test':
    case 'interview':
      return { label: 'In progress', variant: 'secondary' };
    case 'selected':
      return { label: 'Shortlisted', variant: 'sun' };
    case 'rejected':
      return { label: 'Rejected', variant: 'destructive' };
  }
}
