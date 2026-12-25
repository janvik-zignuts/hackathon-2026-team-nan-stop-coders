import { notConnected } from '@/lib/api/notConnected';

import type { QuestionInput } from '../schema';
import type { Interviewer, InterviewTemplate, Question, Round, StarterTemplate } from '../types';

type RequestOptions = { signal?: AbortSignal };

type SuggestVariables = { interviewer: Interviewer; /** The text to replace. */ current: string };

type TemplatesService = {
  current: (options?: RequestOptions) => Promise<InterviewTemplate>;
  starters: (options?: RequestOptions) => Promise<StarterTemplate[]>;
  question: (id: string, options?: RequestOptions) => Promise<Question>;
  saveRounds: (rounds: Round[]) => Promise<InterviewTemplate>;
  applyStarter: (id: string) => Promise<InterviewTemplate>;
  suggestQuestion: (variables: SuggestVariables) => Promise<string>;
  updateQuestion: (variables: { id: string; input: QuestionInput }) => Promise<Question>;
  regenerateQuestion: (id: string) => Promise<Question>;
  removeQuestion: (id: string) => Promise<void>;
};

// The backend has no endpoints for this yet.
export const templatesService: TemplatesService = {
  current: notConnected,
  starters: notConnected,
  question: notConnected,
  saveRounds: notConnected,
  applyStarter: notConnected,
  suggestQuestion: notConnected,
  updateQuestion: notConnected,
  regenerateQuestion: notConnected,
  removeQuestion: notConnected,
};
