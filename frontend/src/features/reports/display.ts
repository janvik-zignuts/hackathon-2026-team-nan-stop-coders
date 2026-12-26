import type { ComponentProps } from 'react';

import type { Badge } from '@/components/ui/badge';
import { stageDisplay } from '@/lib/candidateStage';

import type {
  AskedBy,
  CheckReview,
  ComparedCandidate,
  ComparedRecommendation,
  DecisionEmail,
  Outcome,
  Report,
  ReportStage,
  StepKind,
} from './types';

type BadgeVariant = ComponentProps<typeof Badge>['variant'];

export const reportStageDisplay: Record<ReportStage, { label: string; variant: BadgeVariant }> = {
  ...stageDisplay,
  work_task: { label: 'Work task', variant: 'secondary' },
  group_discussion: { label: 'Group discussion', variant: 'secondary' },
};

export const outcomeLabels: Record<Outcome, string> = {
  move_forward: 'Move forward',
  select: 'Select',
  hold: 'Hold',
  end_hold: 'End hold',
  reject: 'Reject',
};

export const decidedLabels: Record<Outcome, string> = {
  move_forward: 'Moved forward',
  select: 'Selected',
  hold: 'Put on hold',
  end_hold: 'Hold ended',
  reject: 'Rejected',
};

const openEmails: Record<StepKind, DecisionEmail> = {
  test: 'test_open',
  interview: 'interview_invite',
  work_task: 'work_task_open',
  group_discussion: 'discussion_next',
};

/** The email a decision sends. Holding sends none. */
export function emailFor(outcome: Outcome | undefined, nextStep: Report['allowed']['next_step']): DecisionEmail | null {
  if (outcome === 'select') return 'selected';
  if (outcome === 'reject') return 'not_selected';
  return outcome === 'move_forward' && nextStep ? openEmails[nextStep.kind] : null;
}

const checkLabels: Partial<Record<string, string>> = {
  left_screen: 'Left the page',
  page_hidden: 'Left the page',
  other_window: 'Used another window',
  window_blurred: 'Used another window',
  closed_full_screen: 'Left full screen',
  fullscreen_left: 'Left full screen',
  copied: 'Copied text',
  pasted: 'Pasted text',
  no_face: 'No face in view',
  many_faces: 'More than one face in view',
  possible_other_voice: 'Another voice may have been heard',
};
export const checkLabel = (code: string) => checkLabels[code] ?? 'Something to look at';

export const checkReviewDisplay: Record<CheckReview, { label: string; variant: BadgeVariant }> = {
  no_problem: { label: 'No problem', variant: 'success' },
  not_sure: { label: 'Not sure', variant: 'warning' },
  concern: { label: 'Concern', variant: 'destructive' },
};

export const askedByLabels: Record<AskedBy, string> = {
  hr: 'HR interviewer',
  domain: 'Field expert',
  manager: 'Management',
  technical: 'Technical interviewer',
  culture: 'Culture interviewer',
};

/** Where this person's profile is. Someone without a campaign has theirs under Candidates. */
export const getProfileHref = ({ id, campaign_id, type }: Pick<Report, 'id' | 'campaign_id' | 'type'>) =>
  type === 'CAMPAIGN'
    ? `/campaigns/${encodeURIComponent(campaign_id)}/candidates/${encodeURIComponent(id)}`
    : `/candidates/${encodeURIComponent(id)}`;

export const stepNames: Record<StepKind, string> = {
  test: 'Online test',
  interview: 'Interview',
  work_task: 'Work task',
  group_discussion: 'Group discussion',
};

export const confidenceLabels: Record<ComparedRecommendation['confidence'], string> = {
  low: 'AI is not very sure',
  medium: 'AI is fairly sure',
  high: 'AI is sure',
};

/** Withdrawn wins over a decision, which wins over "on hold". */
export function getComparedStage({ stage, on_hold, withdrawn }: ComparedCandidate['application']) {
  if (withdrawn) return { label: 'Withdrawn', variant: 'secondary' as const };
  if (on_hold && stage !== 'selected' && stage !== 'rejected') return { label: 'On hold', variant: 'warning' as const };
  return reportStageDisplay[stage];
}
