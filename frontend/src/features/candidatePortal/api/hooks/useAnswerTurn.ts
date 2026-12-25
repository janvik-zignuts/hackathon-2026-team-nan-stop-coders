import { attemptService } from '../attemptService';
import { useCandidateAction } from './useCandidateAction';

export const useAnswerTurn = (id: string) =>
  useCandidateAction(({ turnId, text }: { turnId: string; text: string }) =>
    // The same ID for every try of this question, so an answer whose reply was lost is not saved twice.
    attemptService.answerTurn(id, turnId, text, `answer-${turnId}`),
  );
