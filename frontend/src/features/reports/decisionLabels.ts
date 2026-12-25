import type { Decision } from './types';

/** The action, as opposed to the status it leads to. */
export const decisionLabels: Record<Decision, string> = {
  shortlisted: 'Shortlist',
  on_hold: 'Hold',
  rejected: 'Reject',
};
