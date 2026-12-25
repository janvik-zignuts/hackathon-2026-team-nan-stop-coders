import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useDeleteNote = () => useCampaignAction(reviewService.deleteNote);
