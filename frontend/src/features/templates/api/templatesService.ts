import { DEMO_STARTERS, DEMO_SUGGESTIONS, DEMO_TEMPLATE } from '@/constants/demo/templates';
import { ApiError } from '@/lib/api/errors';
import { demoResponse } from '@/lib/demo/demoResponse';

import type { QuestionInput } from '../schema';
import type { Interviewer, InterviewTemplate, Question, Round, StarterTemplate } from '../types';

type RequestOptions = { signal?: AbortSignal };

type SuggestVariables = { interviewer: Interviewer; /** The text to replace. */ current: string };

// Demo data until the API is ready. Changes last until the page is reloaded.
let template = DEMO_TEMPLATE;

function nextSuggestion({ interviewer, current }: SuggestVariables): string {
  const suggestions = DEMO_SUGGESTIONS[interviewer];
  return suggestions[(suggestions.indexOf(current) + 1) % suggestions.length];
}

function findQuestion(id: string): Question {
  const question = template.questions.find((item) => item.id === id);
  if (!question) throw new ApiError(404, 'This question was not found.');
  return question;
}

function replaceQuestion(question: Question): Promise<Question> {
  template = {
    ...template,
    questions: template.questions.map((item) => (item.id === question.id ? question : item)),
  };
  return demoResponse(question);
}

export const templatesService = {
  current: (options?: RequestOptions): Promise<InterviewTemplate> => demoResponse(template, options),

  starters: (options?: RequestOptions): Promise<StarterTemplate[]> =>
    demoResponse(
      DEMO_STARTERS.map(({ id, name, description, field }) => ({ id, name, description, field })),
      options,
    ),

  question: async (id: string, options?: RequestOptions): Promise<Question> => demoResponse(findQuestion(id), options),

  saveRounds: (rounds: Round[]): Promise<InterviewTemplate> => {
    template = { ...template, rounds };
    return demoResponse(template);
  },

  applyStarter: async (id: string): Promise<InterviewTemplate> => {
    const starter = DEMO_STARTERS.find((item) => item.id === id);
    if (!starter) throw new ApiError(404, 'This template was not found.');
    template = { ...template, rounds: starter.rounds, questions: starter.questions };
    return demoResponse(template);
  },

  suggestQuestion: (variables: SuggestVariables): Promise<string> =>
    demoResponse(nextSuggestion(variables), { delayMs: 800 }),

  updateQuestion: async ({ id, input }: { id: string; input: QuestionInput }): Promise<Question> =>
    replaceQuestion({ ...findQuestion(id), ...input, minutes: Number(input.minutes) }),

  regenerateQuestion: async (id: string): Promise<Question> => {
    const question = findQuestion(id);
    return replaceQuestion({
      ...question,
      text: nextSuggestion({ interviewer: question.interviewer, current: question.text }),
    });
  },

  removeQuestion: (id: string): Promise<void> => {
    template = { ...template, questions: template.questions.filter((item) => item.id !== id) };
    return demoResponse(undefined);
  },
};
