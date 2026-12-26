import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paged } from '@/lib/pagination';

import type {
  ApplicationAnswers,
  ApplicationNote,
  DeletionRequest,
  DeletionStatus,
  HelpReply,
  HistoryItem,
  HomeAction,
  InterviewWindow,
  Mark,
  Message,
  MessagePreviewInput,
  MessageStatus,
  RatingInput,
  Ratings,
  Resume,
  TimeWindow,
  Warning,
  WarningReview,
  WindowInput,
} from '../types';

type Options = { signal?: AbortSignal };
export type PageParams = { page: number; page_size: number };
export type MessageListParams = PageParams & {
  status?: MessageStatus;
  application_id?: string;
  campaign_id?: string;
};
export type DeletionListParams = PageParams & { status?: DeletionStatus };
export type MarkChange = Pick<Mark, 'marked_by' | 'reason' | 'first_score' | 'first_marked_by'> & {
  id: string;
  score: number;
  changed_by_name: string;
  changed_at: string;
};

/** What `setProctoring` needs of an invitation. */
type SavedInvitation = {
  place?: 'virtual' | 'in_person';
  proctoring?: { is_enabled: boolean } | null;
  questions: unknown[];
};

const { APPLICATIONS, REVIEW } = urls;

/** What the team does with one application after it arrived. */
export const reviewService = {
  // Resume and rules
  resume: (id: string, options?: Options) => api.get<Resume>(APPLICATIONS.PART(id, 'resume'), options),
  matchResume: (id: string) => api.post<{ job_id: string }>(APPLICATIONS.PART(id, 'resume/match')),
  acceptAnyway: (id: string, reason: string) => api.post<unknown>(APPLICATIONS.PART(id, 'accept-anyway'), { reason }),

  // Answers and marks. Each read of the answers is saved in the application's history.
  answers: (id: string, options?: Options) => api.get<ApplicationAnswers>(APPLICATIONS.PART(id, 'answers'), options),
  changeMark: (markId: string, score: number, reason: string) =>
    api.patch<MarkChange>(REVIEW.MARK(markId), { score, reason }),

  // Warnings
  warnings: (id: string, options?: Options) =>
    api.get<{ items: Warning[]; to_check: number }>(APPLICATIONS.PART(id, 'warnings'), options),
  reviewWarning: (warningId: string, review: WarningReview, note: string) =>
    api.post<unknown>(REVIEW.WARNING(warningId), { review, note }),

  // Ratings, notes and history
  ratings: (id: string, options?: Options) => api.get<Ratings>(APPLICATIONS.PART(id, 'ratings'), options),
  rate: (id: string, ratings: RatingInput[]) => api.post<unknown>(APPLICATIONS.PART(id, 'ratings'), { ratings }),
  notes: (id: string, params: PageParams, options?: Options) =>
    api.get<Paged<ApplicationNote>>(`${APPLICATIONS.PART(id, 'notes')}${toQuery(params)}`, options),
  addNote: (id: string, body: string) => api.post<unknown>(APPLICATIONS.PART(id, 'notes'), { body }),
  deleteNote: (noteId: string) => api.delete<unknown>(REVIEW.NOTE(noteId)),
  history: (id: string, params: PageParams, options?: Options) =>
    api.get<Paged<HistoryItem>>(`${APPLICATIONS.PART(id, 'history')}${toQuery(params)}`, options),

  // When a step went wrong
  continueAttempt: (attemptId: string) => api.post<unknown>(REVIEW.CONTINUE_ATTEMPT(attemptId)),
  endAttempt: (attemptId: string) => api.post<unknown>(REVIEW.END_ATTEMPT(attemptId)),
  offerSecondTry: (id: string, stepId: string, window?: TimeWindow) =>
    api.post<unknown>(APPLICATIONS.PART(id, 'second-try'), { step_id: stepId, ...(window && { window }) }),
  leaveOut: (id: string, stepId: string, reason: string) =>
    api.post<unknown>(APPLICATIONS.PART(id, 'leave-out'), { step_id: stepId, reason }),
  putBack: (id: string, stepId: string) =>
    api.delete<unknown>(APPLICATIONS.PART(id, `leave-out/${encodeURIComponent(stepId)}`)),
  interviewWindow: (id: string, options?: Options) =>
    api.get<{ window: InterviewWindow | null }>(APPLICATIONS.PART(id, 'interview-window'), options),
  saveInterviewWindow: (id: string, window: WindowInput) =>
    api.put<{ message_queued: boolean }>(APPLICATIONS.PART(id, 'interview-window'), window),

  /**
   * The API makes the invitation together with the interview time, with the proctoring of the round. This replaces it
   * when the team chose something else. Nothing to do for answers in writing, or for an interview at the company.
   */
  setProctoring: async (id: string, isEnabled: boolean) => {
    const path = urls.VOICE_INTERVIEWS.INVITATION(id);
    const { invitation } = await api.get<{ invitation: SavedInvitation | null }>(path);
    if (!invitation || invitation.place === 'in_person' || !!invitation.proctoring?.is_enabled === isEnabled) return;
    await api.post<unknown>(path, { proctoring: { is_enabled: isEnabled }, questions: invitation.questions });
  },

  // Messages and requests
  previewMessage: (id: string, input: MessagePreviewInput) =>
    api.post<{ subject: string; body: string }>(APPLICATIONS.PART(id, 'message-preview'), input),
  messages: (params: MessageListParams, options?: Options) =>
    api.get<Paged<Message>>(`${REVIEW.MESSAGES}${toQuery(params)}`, options),
  resendMessage: (messageId: string) => api.post<unknown>(REVIEW.RESEND(messageId)),
  replyToHelp: (requestId: string, reply: HelpReply) => api.post<unknown>(REVIEW.HELP_REPLY(requestId), reply),
  /** Both are for the organisation's owner only. */
  deletionRequests: (params: DeletionListParams, options?: Options) =>
    api.get<Paged<DeletionRequest>>(`${REVIEW.DELETION_REQUESTS}${toQuery(params)}`, options),
  completeDeletion: (requestId: string) =>
    api.post<{ resume_deleted: boolean | null }>(REVIEW.COMPLETE_DELETION(requestId)),

  homeActions: (options?: Options) => api.get<{ items: HomeAction[]; total: number }>(REVIEW.HOME_ACTIONS, options),
};
