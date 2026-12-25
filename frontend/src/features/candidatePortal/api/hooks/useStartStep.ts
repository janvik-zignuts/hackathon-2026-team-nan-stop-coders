import type { AttemptMode, StepNotice } from '../../types';
import { attemptService } from '../attemptService';
import { useCandidateAction } from './useCandidateAction';

/** Accepts the notice that was on the screen, then starts the clock. */
export const useStartStep = (notice: StepNotice) =>
  useCandidateAction(async (mode: AttemptMode) => {
    if (!notice.accepted) await attemptService.acceptNotice(notice.step_id, notice.version);
    return attemptService.start(notice.step_id, mode);
  });
