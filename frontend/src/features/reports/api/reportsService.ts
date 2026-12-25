import { api } from '@/lib/api/client';
import { followJob } from '@/lib/api/followJob';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';

import type {
  Answers,
  Comparison,
  Decision,
  DecisionBody,
  DecisionResult,
  HelpReplyBody,
  HistoryItem,
  Message,
  MessagePreview,
  Note,
  Page,
  PageQuery,
  PersonalLink,
  PreviewBody,
  Ratings,
  Report,
  Resume,
  ResumeQuestionPatch,
  ResumeQuestions,
  SkillRating,
  WarningList,
  WarningReview,
  WindowInput,
} from '../types';

type RequestOptions = { signal?: AbortSignal };
export type CompareQuery = { campaignId: string; jobId: string; ids: string[] };

const { APPLICATIONS, CAMPAIGNS, MESSAGES, REVIEWS } = urls;

export const reportsService = {
  detail: (id: string, options?: RequestOptions) => api.get<Report>(APPLICATIONS.DETAIL(id), options),
  /** The API records who opened the answers, so ask only when someone does. */
  answers: (id: string, options?: RequestOptions) => api.get<Answers>(APPLICATIONS.ANSWERS(id), options),
  warnings: (id: string, options?: RequestOptions) => api.get<WarningList>(APPLICATIONS.WARNINGS(id), options),
  ratings: (id: string, options?: RequestOptions) => api.get<Ratings>(APPLICATIONS.RATINGS(id), options),
  resume: (id: string, options?: RequestOptions) => api.get<Resume>(APPLICATIONS.RESUME(id), options),
  notes: (id: string, query: PageQuery, options?: RequestOptions) =>
    api.get<Page<Note>>(`${APPLICATIONS.NOTES(id)}${toQuery(query)}`, options),
  decisions: (id: string, query: PageQuery, options?: RequestOptions) =>
    api.get<Page<Decision>>(`${APPLICATIONS.DECISIONS(id)}${toQuery(query)}`, options),
  history: (id: string, query: PageQuery, options?: RequestOptions) =>
    api.get<Page<HistoryItem>>(`${APPLICATIONS.HISTORY(id)}${toQuery(query)}`, options),
  messages: (id: string, query: PageQuery, options?: RequestOptions) =>
    api.get<Page<Message>>(`${MESSAGES.LIST}${toQuery({ application_id: id, ...query })}`, options),
  resumeQuestions: (id: string, options?: RequestOptions) =>
    api.get<ResumeQuestions>(APPLICATIONS.RESUME_QUESTIONS(id), options),
  compare: ({ campaignId, jobId, ids }: CompareQuery, options?: RequestOptions) =>
    api.get<Comparison>(
      `${CAMPAIGNS.COMPARE(campaignId, jobId)}?${new URLSearchParams(ids.map((id) => ['ids', id]))}`,
      options,
    ),
  /** What the candidate would read. Saves and sends nothing. */
  previewMessage: (id: string, body: PreviewBody, options?: RequestOptions) =>
    api.post<MessagePreview>(APPLICATIONS.MESSAGE_PREVIEW(id), body, options),

  decide: (id: string, body: DecisionBody) => api.post<DecisionResult>(APPLICATIONS.DECISIONS(id), body),
  acceptAnyway: (id: string, reason: string) => api.post<unknown>(APPLICATIONS.ACCEPT_ANYWAY(id), { reason }),
  leaveOut: (id: string, body: { step_id: string; reason: string }) =>
    api.post<unknown>(APPLICATIONS.LEAVE_OUT(id), body),
  countAgain: (id: string, stepId: string) => api.delete<unknown>(APPLICATIONS.LEFT_OUT_STEP(id, stepId)),
  offerSecondTry: (id: string, body: { step_id: string; window?: WindowInput }) =>
    api.post<unknown>(APPLICATIONS.SECOND_TRY(id), body),
  offerTime: (id: string, body: WindowInput & { notify: boolean; message?: string }) =>
    api.put<{ message_queued: boolean }>(APPLICATIONS.INTERVIEW_WINDOW(id), body),
  createPersonalLink: (id: string) => api.post<PersonalLink>(APPLICATIONS.PERSONAL_LINK(id)),

  /** AI works on it later: the report's `recommendation_job` says how far it is. */
  askAi: (id: string) => api.post<unknown>(APPLICATIONS.RECOMMENDATION(id)),
  setReviewed: (id: string, reviewed: boolean) => api.put<unknown>(APPLICATIONS.REVIEWED(id), { reviewed }),

  /** 409 with `needs_confirmation` when `replaceEdits` is false and a person changed a question. */
  prepareResumeQuestions: (id: string, replaceEdits: boolean) =>
    api.post<unknown>(`${APPLICATIONS.SUGGEST_RESUME_QUESTIONS(id)}${toQuery({ replace_edits: replaceEdits })}`),
  updateResumeQuestion: (id: string, questionId: string, body: ResumeQuestionPatch) =>
    api.patch<ResumeQuestions>(APPLICATIONS.RESUME_QUESTION(id, questionId), body),
  removeResumeQuestion: (id: string, questionId: string) =>
    api.delete<ResumeQuestions>(APPLICATIONS.RESUME_QUESTION(id, questionId)),

  continueAttempt: (attemptId: string) => api.post<unknown>(REVIEWS.CONTINUE_ATTEMPT(attemptId)),
  endAttempt: (attemptId: string) => api.post<unknown>(REVIEWS.END_ATTEMPT(attemptId)),
  replyToHelp: ({ requestId, body }: { requestId: string; body: HelpReplyBody }) =>
    api.post<unknown>(REVIEWS.REPLY_HELP(requestId), body),

  changeMark: ({ markId, body }: { markId: string; body: { score: number; reason: string } }) =>
    api.patch<unknown>(REVIEWS.MARK(markId), body),
  reviewWarning: ({ warningId, body }: { warningId: string; body: { review: WarningReview; note: string } }) =>
    api.post<unknown>(REVIEWS.WARNING_REVIEW(warningId), body),
  /** Exactly one for each skill. They are final. */
  rate: (id: string, ratings: SkillRating[]) => api.post<unknown>(APPLICATIONS.RATINGS(id), { ratings }),
  addNote: (id: string, body: string) => api.post<unknown>(APPLICATIONS.NOTES(id), { body }),
  deleteNote: (noteId: string) => api.delete<unknown>(REVIEWS.NOTE(noteId)),

  /** Waits until the email is sent, refused, or takes longer than usual. */
  resendMessage: async (messageId: string) => {
    const { job_id } = await api.post<{ job_id: string }>(MESSAGES.RESEND(messageId));
    return followJob(job_id);
  },
  /** Compares the resume with the position again, and waits for the answer. */
  matchResume: async (id: string) => {
    const { job_id } = await api.post<{ job_id: string }>(APPLICATIONS.RESUME_MATCH(id));
    return followJob(job_id);
  },
};
