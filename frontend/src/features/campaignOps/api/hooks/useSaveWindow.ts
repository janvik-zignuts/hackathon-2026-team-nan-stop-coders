import type { WindowInput } from '../../types';
import { reviewService } from '../reviewService';
import { trySetProctoring } from '../trySetProctoring';
import { useCampaignAction } from './useCampaignAction';

export const useSaveWindow = (id: string) =>
  useCampaignAction(async ({ isProctored, ...window }: WindowInput & { isProctored?: boolean }) => {
    const { message_queued } = await reviewService.saveInterviewWindow(id, window);
    return { message_queued, isProctoringSaved: await trySetProctoring(id, isProctored) };
  });
