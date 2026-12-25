import type { WindowInput } from '../../types';
import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useSaveWindow = (id: string) =>
  useCampaignAction((window: WindowInput) => reviewService.saveInterviewWindow(id, window));
