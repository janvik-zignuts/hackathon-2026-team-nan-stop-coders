import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type {
  AnswerValue,
  Attempt,
  AttemptMode,
  AttemptSummary,
  Contact,
  Interview,
  OwnWarnings,
  RunResult,
  StepNotice,
  SubmitResult,
  TurnAnswerResult,
  WarningInput,
} from '../types';

type Options = { signal?: AbortSignal };

/** The next question of an interview is written by AI, which can take a while. */
const TURN_TIMEOUT_MS = 60_000;

const { CANDIDATE } = urls;

/** Taking the test and the interview, with the candidate's own cookie. */
export const attemptService = {
  notice: (stepId: string, options?: Options) => api.get<StepNotice>(CANDIDATE.STEP(stepId, 'notice'), options),
  acceptNotice: (stepId: string, version: number) => api.post<unknown>(CANDIDATE.STEP(stepId, 'notice'), { version }),
  /** Answers with the running attempt when there is one already. */
  start: (stepId: string, mode: AttemptMode) =>
    api.post<AttemptSummary>(CANDIDATE.STEP(stepId, 'attempts'), { mode }, { timeoutMs: TURN_TIMEOUT_MS }),

  attempt: (id: string, options?: Options) => api.get<Attempt>(CANDIDATE.ATTEMPT(id), options),
  saveAnswer: (id: string, questionId: string, value: AnswerValue) =>
    api.put<{ saved_at: string }>(CANDIDATE.ANSWER(id, questionId), value),
  /** Only for a work task with code. Without `custom_input` the examples run. */
  run: (id: string, input: { language: string; code: string; custom_input?: string }) =>
    api.post<RunResult>(CANDIDATE.ATTEMPT_PART(id, 'run'), input),
  runResult: (id: string, runId: string) =>
    api.get<RunResult>(CANDIDATE.ATTEMPT_PART(id, `runs/${encodeURIComponent(runId)}`)),
  submit: (id: string) => api.post<SubmitResult>(CANDIDATE.ATTEMPT_PART(id, 'submit')),

  sendWarnings: (id: string, items: WarningInput[]) =>
    api.post<unknown>(CANDIDATE.ATTEMPT_PART(id, 'warnings'), { items }),
  warnings: (id: string, options?: Options) => api.get<OwnWarnings>(CANDIDATE.ATTEMPT_PART(id, 'warnings'), options),
  /** Once. An empty list skips it. */
  explain: (id: string, items: { warning_id: string; text: string }[]) =>
    api.post<OwnWarnings>(CANDIDATE.ATTEMPT_PART(id, 'explanations'), { items }),

  heartbeat: (id: string, options?: Options) =>
    api.post<Contact>(CANDIDATE.ATTEMPT_PART(id, 'heartbeat'), undefined, options),
  changeMode: (id: string, mode: AttemptMode) =>
    api.patch<AttemptSummary>(CANDIDATE.ATTEMPT_PART(id, 'mode'), { mode }),
  interview: (id: string, options?: Options) => api.get<Interview>(CANDIDATE.ATTEMPT_PART(id, 'interview'), options),
  /** Send the same `request_id` again when a try fails, so that an answer is never saved twice. */
  answerTurn: (id: string, turnId: string, text: string, requestId: string) =>
    api.post<TurnAnswerResult>(
      CANDIDATE.TURN_ANSWER(id, turnId),
      { text, request_id: requestId },
      { timeoutMs: TURN_TIMEOUT_MS },
    ),
};
