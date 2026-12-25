import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useLeaveOut = (id: string) =>
  useCampaignAction(({ stepId, reason }: { stepId: string; reason: string }) =>
    reviewService.leaveOut(id, stepId, reason),
  );
