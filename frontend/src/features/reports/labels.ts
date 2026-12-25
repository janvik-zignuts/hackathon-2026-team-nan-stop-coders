import type { ComponentProps } from 'react';

import type { Badge } from '@/components/ui/badge';

import type {
  Attempt,
  HelpStatus,
  HelpType,
  InterviewerRole,
  MarkedBy,
  Message,
  Outcome,
  Recommendation,
  Report,
  RuleName,
  StepKind,
  WarningReview,
  WarningType,
} from './types';

type Display = { label: string; variant: ComponentProps<typeof Badge>['variant'] };

export const STEP_NAMES: Record<StepKind, string> = { test: 'Online test', interview: 'Interview' };

/** Withdrawn wins over a decision, which wins over "on hold". */
export function getStageDisplay({ stage, on_hold }: Pick<Report, 'stage' | 'on_hold'>, isWithdrawn: boolean): Display {
  if (isWithdrawn) return { label: 'Withdrawn', variant: 'secondary' };
  if (stage === 'selected') return { label: 'Shortlisted', variant: 'sun' };
  if (stage === 'rejected') return { label: 'Rejected', variant: 'destructive' };
  if (on_hold) return { label: 'On hold', variant: 'warning' };
  return { label: stage === 'applied' ? 'Applied' : STEP_NAMES[stage], variant: 'secondary' };
}

export const RULE_NAMES: Record<RuleName, string> = {
  degree: 'Course',
  graduation_year: 'Graduation year',
  marks: 'Marks',
  experience: 'Experience',
  location: 'City',
};

export const ATTEMPT_STATES: Record<Attempt['state'], string> = {
  open: 'Taking it now',
  dropped: 'Connection lost',
  needs_team: 'Stopped, waiting for you',
  submitted: 'Finished',
};

export const HELP_TITLES: Record<HelpType, string> = {
  extra_time: 'Asked for extra time',
  text_only: 'Asked to answer by typing only',
  fewer_checks: 'Asked for no camera checks',
  human_interview: 'Asked to talk to a person',
  no_agreement: 'Does not agree with the conditions',
  other: 'Asked for help',
};

export const HELP_STATUSES: Record<HelpStatus, Display> = {
  waiting: { label: 'Waiting for your answer', variant: 'warning' },
  approved: { label: 'Approved', variant: 'success' },
  talking: { label: 'You replied', variant: 'sun' },
  arranged: { label: 'Talk with a person arranged', variant: 'success' },
};

export const MARKED_BY: Record<MarkedBy, string> = {
  key: 'Marked by the answer key',
  tests: 'Marked by running the code',
  ai: 'Suggested by AI',
  person: 'Marked by a person',
};

export const ASKED_BY: Record<InterviewerRole, string> = {
  hr: 'HR interviewer',
  domain: 'Field expert',
  manager: 'Manager',
  technical: 'Technical interviewer',
  culture: 'Culture interviewer',
};

export const RECOMMENDATION_VARIANTS: Record<Recommendation['label'], Display['variant']> = {
  recommend_advance: 'success',
  review_further: 'sun',
  not_recommended: 'warning',
};

export const CONFIDENCE: Record<Recommendation['confidence'], string> = {
  low: 'AI is not very sure',
  medium: 'AI is fairly sure',
  high: 'AI is sure',
};

export const NOT_ASKED = 'Not asked, the time ran out';

export const WARNING_TITLES: Record<WarningType, string> = {
  left_screen: 'Left the screen',
  other_window: 'Opened another window',
  closed_full_screen: 'Closed full screen',
  copied: 'Copied text',
  pasted: 'Pasted text',
  no_face: 'No face in the picture',
  many_faces: 'More than one face in the picture',
};

export const REVIEW_DISPLAY: Record<WarningReview, Display> = {
  no_problem: { label: 'No problem', variant: 'success' },
  not_sure: { label: 'Not sure', variant: 'warning' },
  concern: { label: 'Concern', variant: 'destructive' },
};

export const OUTCOME_DISPLAY: Record<Outcome, Display> = {
  move_forward: { label: 'Moved forward', variant: 'secondary' },
  hold: { label: 'Put on hold', variant: 'warning' },
  end_hold: { label: 'Hold ended', variant: 'secondary' },
  select: { label: 'Shortlisted', variant: 'sun' },
  reject: { label: 'Rejected', variant: 'destructive' },
};

export const MESSAGE_STATUSES: Record<Message['status'], Display> = {
  queued: { label: 'Waiting to be sent', variant: 'secondary' },
  sent: { label: 'Sent', variant: 'success' },
  failed: { label: 'Not sent', variant: 'destructive' },
  simulated: { label: 'Not sent, email is not set up', variant: 'warning' },
};

/** 1 to 5, for the ratings of the team. */
export const LEVELS = ['Not shown', 'Weak', 'Fair', 'Good', 'Strong'] as const;

export const formatLevel = (value: number) => `${value}, ${LEVELS[value - 1]?.toLowerCase() ?? ''}`;

export const getFirstName = (name: string) => name.trim().split(/\s+/)[0] || 'the candidate';

export const countOf = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;
