import type { ComponentProps } from 'react';

import type { IllustrationName } from '@/components/illustration';
import type { PanelTone } from '@/components/panel';
import type { Badge } from '@/components/ui/badge';
import { ApiError } from '@/lib/api/errors';
import { formatDay } from '@/lib/formatDate';

import type {
  ApplicationDetail,
  CampaignListItem,
  CampaignStatus,
  DecisionOutcome,
  HelpType,
  MessageStatus,
  MessageTemplate,
  QuestionType,
  TimeWindow,
  WarningReview,
  WarningType,
} from './types';

type BadgeVariant = ComponentProps<typeof Badge>['variant'];

export const campaignStatusDisplay: Record<
  CampaignStatus,
  { label: string; variant: BadgeVariant; tone: PanelTone; illustration: IllustrationName }
> = {
  published: { label: 'Active', variant: 'success', tone: 'mint', illustration: 'field-it' },
  draft: { label: 'Draft', variant: 'secondary', tone: 'coral', illustration: 'field-commerce' },
  paused: { label: 'Paused', variant: 'warning', tone: 'sun', illustration: 'field-marketing' },
  closed: { label: 'Closed', variant: 'secondary', tone: 'muted', illustration: 'field-marketing' },
};

export const questionTypeLabels: Record<QuestionType, string> = {
  choice: 'Multiple choice',
  written: 'Written',
  case: 'Case study',
  code: 'Code',
};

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

/** The message of any failed request, ready to show, with each thing the server objected to. */
export const errorText = (error: unknown) => {
  if (!(error instanceof ApiError)) return 'Something went wrong. Please try again.';
  const fields = Object.values(error.fieldErrors);
  if (fields.length) return fields.join(' ');
  const { missing } = error.data as { missing?: { text: string }[] };
  return missing?.length ? `${error.message} ${missing.map(({ text }) => `${text}.`).join(' ')}` : error.message;
};

/** A list from the details of a refusal, such as `missing` of a 409. */
export function refusalData<T>(error: unknown): Partial<T> {
  return error instanceof ApiError && error.data && typeof error.data === 'object' ? (error.data as Partial<T>) : {};
}

export const warningLabels: Record<WarningType, string> = {
  left_screen: 'Left the page',
  other_window: 'Used another window',
  closed_full_screen: 'Closed full screen',
  copied: 'Tried to copy text',
  pasted: 'Tried to paste text',
  no_face: 'No face in the camera',
  many_faces: 'More than one face in the camera',
};

export const warningReviewDisplay: Record<WarningReview, { label: string; variant: BadgeVariant }> = {
  concern: { label: 'Concern', variant: 'destructive' },
  no_problem: { label: 'No problem', variant: 'success' },
  not_sure: { label: 'Not sure', variant: 'warning' },
};

export const helpLabels: Record<HelpType, string> = {
  extra_time: 'Needs more time',
  text_only: 'Wants to answer by text only',
  fewer_checks: 'Needs the camera checks off',
  human_interview: 'Wants to talk to a person, not to AI',
  no_agreement: 'Does not agree to the checks',
  other: 'Something else',
};

export const messageStatusDisplay: Record<MessageStatus, { label: string; variant: BadgeVariant }> = {
  queued: { label: 'Waiting', variant: 'secondary' },
  sent: { label: 'Sent', variant: 'success' },
  failed: { label: 'Not sent', variant: 'destructive' },
  simulated: { label: 'Email is off', variant: 'warning' },
};

export const messageLabels: Record<MessageTemplate, string> = {
  application_received: 'Application received',
  added_by_company: 'Added by your team',
  added_direct: 'Added without a campaign',
  new_link: 'New personal link',
  test_open: 'Test is open',
  interview_invite: 'Interview invitation',
  work_task_open: 'Work task is open',
  discussion_next: 'Group discussion is next',
  new_time: 'New interview time',
  voice_interview_virtual: 'AI interview invitation, online',
  voice_interview_in_person: 'AI interview invitation, at your office',
  interview_ended: 'Interview ended early',
  second_try: 'Second try',
  help_reply: 'Answer to a request',
  campaign_open_again: 'Campaign is open again',
  selected: 'Selected',
  not_selected: 'Not selected',
  data_deleted: 'Data deleted',
};

/** What two `datetime-local` inputs hold, as the API wants it. */
export const toTimeWindow = ({ startsAt, endsAt }: { startsAt: string; endsAt: string }): TimeWindow => ({
  starts_at: new Date(startsAt).toISOString(),
  ends_at: new Date(endsAt).toISOString(),
  time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
});

export const PROCTORING_NOT_SAVED = 'Proctoring was not changed. Use “Create a new link” under Interview to try again.';

/** The fields of a refused time, for `applyApiErrors`. */
export const WINDOW_ERRORS = {
  starts_at: 'startsAt',
  ends_at: 'endsAt',
  'window.starts_at': 'startsAt',
  'window.ends_at': 'endsAt',
} as const;

/** Approved help can leave the camera out. */
export const canUseCamera = ({ support }: Pick<ApplicationDetail, 'support'>) =>
  !support?.camera_off && !support?.text_only;
