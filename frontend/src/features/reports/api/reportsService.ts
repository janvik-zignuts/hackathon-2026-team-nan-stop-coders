import { api } from '@/lib/api/client';
import { notConnected } from '@/lib/api/notConnected';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import { MAX_PAGE_SIZE, type Paged } from '@/lib/pagination';

import type {
  Answers,
  CheckReview,
  Comparison,
  Decision,
  DecisionEmail,
  DecisionRequest,
  Discussion,
  Report,
  ReportCheck,
  ReportPerson,
  TimeWindow,
  Transcript,
} from '../types';

type RequestOptions = { signal?: AbortSignal };

export type CompareQuery = { campaignId: string; jobId: string; ids: string[] };

const { APPLICATIONS, CAMPAIGNS, CANDIDATES, REVIEW, VOICE_INTERVIEWS } = urls;

/** Not before the first round, and not after the person's data was removed, which closes them without a decision. */
const canHaveReport = ({ has_interview, stage, is_closed }: ReportPerson) =>
  has_interview && stage !== 'applied' && (!is_closed || stage === 'selected' || stage === 'rejected');

/** Every `id` is the application's. */
export const reportsService = {
  /**
   * Everyone who is in a round, or was, newest first. The API has no list of reports, and its list of candidates
   * cannot leave out the others, so this reads every page of it.
   */
  people: async (options?: RequestOptions): Promise<ReportPerson[]> => {
    const people: ReportPerson[] = [];
    for (let page = 1, read = 0; ; page += 1) {
      const query = toQuery({ include_closed: true, page, page_size: MAX_PAGE_SIZE });
      const { items, total } = await api.get<Paged<ReportPerson>>(`${CANDIDATES.LIST}${query}`, options);
      people.push(...items.filter(canHaveReport));
      read += items.length;
      if (!items.length || read >= total) return people;
    }
  },
  detail: (id: string, options?: RequestOptions) => api.get<Report>(APPLICATIONS.PART(id, 'report'), options),
  /** Also marks first when marking failed. The new report is ready some time later. */
  makeAgain: (id: string) => api.post<{ job_id: string }>(APPLICATIONS.PART(id, 'recommendation')),
  markReviewed: (id: string) => api.put<unknown>(APPLICATIONS.PART(id, 'reviewed'), { reviewed: true }),

  /** Each read is saved in the application's history. */
  answers: (id: string, options?: RequestOptions) => api.get<Answers>(APPLICATIONS.PART(id, 'answers'), options),

  /** Newest first. */
  decisions: (id: string, options?: RequestOptions) =>
    api.get<{ items: Decision[] }>(APPLICATIONS.PART(id, 'decisions'), options),
  decide: (id: string, decision: DecisionRequest) =>
    api.post<{ message_queued: boolean }>(APPLICATIONS.PART(id, 'decisions'), decision),
  previewEmail: (id: string, template: DecisionEmail, window?: TimeWindow) =>
    api.post<{ subject: string; body: string }>(APPLICATIONS.PART(id, 'message-preview'), { template, ...window }),

  reviewWarning: (warningId: string, review: CheckReview, note: string) =>
    api.post<unknown>(REVIEW.WARNING(warningId), { review, note }),
  reviewVoiceEvent: (sessionId: string, eventId: ReportCheck['id'], review: CheckReview, note: string) =>
    api.put<unknown>(VOICE_INTERVIEWS.REVIEW_EVENT(sessionId, eventId), { review, note }),

  voiceInterviews: (id: string, options?: RequestOptions) =>
    api.get<{ items: { id: string }[] }>(APPLICATIONS.PART(id, 'voice-interviews'), options),
  discussion: (sessionId: string, options?: RequestOptions) =>
    api.get<Discussion>(VOICE_INTERVIEWS.DISCUSSION(sessionId), options),

  compare: ({ campaignId, jobId, ids }: CompareQuery, options?: RequestOptions) =>
    api.get<Comparison>(
      `${CAMPAIGNS.COMPARE(campaignId, jobId)}?${new URLSearchParams(ids.map((id) => ['ids', id]))}`,
      options,
    ),

  /** The transcript page is not connected yet. null when the report exists but its transcript does not. */
  transcript: notConnected as (id: string, options?: RequestOptions) => Promise<Transcript | null>,
};
