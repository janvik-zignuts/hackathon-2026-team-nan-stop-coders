import type { BackgroundJob, Outcome, Report, StepResult } from './types';

/** What the API would accept now, so that no button leads to a refusal. The API decides in the end. */

/** Then AI takes unusually long, and nothing waits for it any more. */
const STOP_WAITING_MS = 10 * 60_000;

/** AI is busy with it now. */
export const isWorking = (job: BackgroundJob | null | undefined): boolean =>
  !!job &&
  (job.status === 'queued' || job.status === 'running') &&
  Date.now() - new Date(job.created_at).getTime() < STOP_WAITING_MS;

export const isDecided = ({ stage }: Pick<Report, 'stage'>) => stage === 'selected' || stage === 'rejected';

/** The team can still change something about this person's steps. */
export const canChange = (report: Report) => report.allowed.can_update && !isDecided(report);

const getLatestAttempt = (report: Report, stepId: string) =>
  report.attempts.filter(({ step_id }) => step_id === stepId).sort((a, b) => b.number - a.number)[0];

const hasSecondTry = (report: Report, stepId: string) => report.second_tries.some(({ step_id }) => step_id === stepId);

export function getOutcomes(report: Report): Outcome[] {
  if (!report.allowed.can_decide) return [];
  const isStepRunning = report.steps.some(({ step_id }) => {
    const latest = getLatestAttempt(report, step_id);
    return latest && latest.state !== 'submitted';
  });
  const canMove = report.allowed.next_step && report.campaign_status !== 'closed' && !isStepRunning;
  return [
    ...(canMove ? (['move_forward'] as const) : []),
    ...(report.stage === 'applied' ? [] : (['select'] as const)),
    report.on_hold ? 'end_hold' : 'hold',
    'reject',
  ];
}

/** AI needs at least one finished step that counts. */
export const canAskAi = (report: Report) =>
  !report.withdrawn_at && report.steps.some(({ finished, left_out }) => finished && !left_out);

export function canLeaveOut(report: Report, step: StepResult): boolean {
  if (!canChange(report) || step.left_out || step.finished) return false;
  const latest = getLatestAttempt(report, step.step_id);
  const isRunning = latest?.state === 'open' || latest?.state === 'dropped';
  // At least one step must count.
  return !isRunning && report.steps.some((other) => other.step_id !== step.step_id && !other.left_out);
}

export function canOfferSecondTry(report: Report, step: StepResult): boolean {
  const latest = getLatestAttempt(report, step.step_id);
  return (
    canChange(report) &&
    report.campaign_status !== 'closed' &&
    !step.left_out &&
    !hasSecondTry(report, step.step_id) &&
    (latest?.state === 'submitted' || latest?.state === 'needs_team')
  );
}

/** The candidate still has to join the interview, so a time can be offered or changed. */
export function canOfferTime(report: Report): boolean {
  const step = report.steps.find(({ kind }) => kind === 'interview');
  if (!step || step.left_out || !canChange(report)) return false;
  if (report.stage !== 'interview' || report.campaign_status === 'closed') return false;
  const attempts = report.attempts.filter(({ step_id }) => step_id === step.step_id);
  if (!attempts.length) return true;
  return attempts.every(({ state }) => state === 'submitted') && hasSecondTry(report, step.step_id);
}
