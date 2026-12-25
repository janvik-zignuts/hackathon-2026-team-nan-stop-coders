import type { WarningReview } from '../../types';
import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useReviewWarning = () =>
  useCampaignAction(({ id, review, note }: { id: string; review: WarningReview; note: string }) =>
    reviewService.reviewWarning(id, review, note),
  );
