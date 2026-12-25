import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useAddNote = (id: string) => useCampaignAction((body: string) => reviewService.addNote(id, body));
