import type { AttemptMode } from '../../types';
import { attemptService } from '../attemptService';
import { useCandidateAction } from './useCandidateAction';

export const useChangeMode = (id: string) =>
  useCandidateAction((mode: AttemptMode) => attemptService.changeMode(id, mode));
