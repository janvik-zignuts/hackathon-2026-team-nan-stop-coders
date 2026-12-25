import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useAttemptAction = () =>
  useCampaignAction(({ id, action }: { id: string; action: 'continue' | 'end' }) =>
    action === 'continue' ? reviewService.continueAttempt(id) : reviewService.endAttempt(id),
  );
