import type { Outcome, StepResult, TeamRequest } from './types';

/** The pop-up that is open on a report. */
export type ReportDialog =
  | { kind: 'time' | 'accept' }
  | { kind: 'decide'; outcome?: Outcome }
  | { kind: 'help'; request: TeamRequest & { id: string } }
  | { kind: 'leaveOut' | 'countAgain' | 'secondTry'; step: StepResult }
  | { kind: 'continue' | 'end'; attemptId: string };

export type OpenDialog = (dialog: ReportDialog) => void;
