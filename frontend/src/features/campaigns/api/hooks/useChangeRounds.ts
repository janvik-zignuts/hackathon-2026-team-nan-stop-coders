import type { InterviewSetup, RoundContent } from '../../types';
import { useRoundsMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useSaveInterviewers = (id: string) =>
  useRoundsMutation(id, ({ stepId, setup }: { stepId: string; setup: InterviewSetup }, updated_at) =>
    campaignsService.saveInterviewers(stepId, { ...setup, updated_at }),
  );

/** The content of a round without questions. */
export const useSaveContent = (id: string, stepId: string) =>
  useRoundsMutation(id, (content: RoundContent, updated_at) =>
    campaignsService.saveContent(stepId, { content, updated_at }),
  );

export const useApproveRound = (id: string) =>
  useRoundsMutation(id, (stepId: string, updated_at) => campaignsService.approveRound(stepId, { updated_at }));

export const useReopenRound = (id: string) =>
  useRoundsMutation(id, (stepId: string) => campaignsService.reopenRound(stepId));

/** The variable is the ID of the position. */
export const useFinalisePosition = (id: string) =>
  useRoundsMutation(id, (jobId: string, updated_at) => campaignsService.finalise(id, jobId, { updated_at }));

export const useReopenPosition = (id: string) =>
  useRoundsMutation(id, (jobId: string) => campaignsService.reopenPosition(id, jobId));
