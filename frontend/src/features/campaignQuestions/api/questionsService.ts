import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paginated } from '@/lib/platform/types';

import type {
  ApprovedQuestions,
  CampaignForQuestions,
  CampaignVersion,
  FromSavedBody,
  InRound,
  InterviewQuestionBody,
  InterviewQuestionChanged,
  Questions,
  QuestionType,
  SavedQuestion,
  TestQuestionBody,
  TestQuestionChanged,
  TestQuestionsChanged,
} from '../types';

type RequestOptions = { signal?: AbortSignal };

export type SavedQuestionListParams = {
  page: number;
  page_size: number;
  search: string;
  type: QuestionType | null;
};

// One function for each endpoint. `job_id` is needed as soon as a campaign has more than one position.
export const questionsService = {
  list: (campaignId: string, jobId: string, options?: RequestOptions) =>
    api.get<Questions>(`${urls.CAMPAIGNS.QUESTIONS(campaignId)}${toQuery({ job_id: jobId })}`, options),
  /** Skills and step times of each position. */
  getCampaign: (campaignId: string, options?: RequestOptions) =>
    api.get<CampaignForQuestions>(urls.CAMPAIGNS.DETAIL(campaignId), options),

  addTest: (campaignId: string, body: TestQuestionBody & InRound) =>
    api.post<TestQuestionChanged>(urls.CAMPAIGNS.TEST_QUESTIONS(campaignId), body),
  updateTest: (id: string, body: Partial<TestQuestionBody>) =>
    api.patch<TestQuestionChanged>(urls.QUESTIONS.TEST(id), body),
  approveTest: (id: string) => api.post<TestQuestionChanged>(urls.QUESTIONS.APPROVE_TEST(id)),
  approveTests: (campaignId: string, jobId: string, ids: string[]) =>
    api.post<ApprovedQuestions>(`${urls.CAMPAIGNS.APPROVE_ALL_QUESTIONS(campaignId)}${toQuery({ job_id: jobId })}`, {
      ids,
    }),
  orderTests: (campaignId: string, jobId: string, /** Every question of one round. */ ids: string[]) =>
    api.put<TestQuestionsChanged>(`${urls.CAMPAIGNS.TEST_QUESTION_ORDER(campaignId)}${toQuery({ job_id: jobId })}`, {
      ids,
    }),
  removeTest: (id: string) => api.delete<CampaignVersion>(urls.QUESTIONS.TEST(id)),
  addFromSaved: (campaignId: string, jobId: string, body: FromSavedBody) =>
    api.post<TestQuestionsChanged>(
      `${urls.CAMPAIGNS.QUESTIONS_FROM_SAVED(campaignId)}${toQuery({ job_id: jobId })}`,
      body,
    ),

  addInterview: (campaignId: string, body: InterviewQuestionBody & InRound) =>
    api.post<InterviewQuestionChanged>(urls.CAMPAIGNS.INTERVIEW_QUESTIONS(campaignId), body),
  updateInterview: (id: string, body: Partial<InterviewQuestionBody>) =>
    api.patch<InterviewQuestionChanged>(urls.QUESTIONS.INTERVIEW(id), body),
  removeInterview: (id: string) => api.delete<CampaignVersion>(urls.QUESTIONS.INTERVIEW(id)),

  /** Works in the background. The question keeps its ID and place, and its round needs approval again. */
  requestAnother: (stepId: string, questionId: string) =>
    api.post<{ job_id: string }>(urls.ROUNDS.ANOTHER_QUESTION(stepId, questionId)),

  listSaved: (params: SavedQuestionListParams, options?: RequestOptions) =>
    api.get<Paginated<SavedQuestion>>(`${urls.QUESTIONS.SAVED}${toQuery(params)}`, options),
  save: (questionId: string) => api.post<SavedQuestion>(urls.QUESTIONS.SAVED, { question_id: questionId }),
  removeSaved: (id: string) => api.delete<void>(urls.QUESTIONS.SAVED_ITEM(id)),
};
