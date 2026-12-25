import { attemptService } from '../attemptService';
import { useCandidateAction } from './useCandidateAction';

export const useExplainWarnings = (id: string) =>
  useCandidateAction((items: { warning_id: string; text: string }[]) => attemptService.explain(id, items));
