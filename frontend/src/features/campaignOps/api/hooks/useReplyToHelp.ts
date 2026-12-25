import type { HelpReply } from '../../types';
import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useReplyToHelp = () =>
  useCampaignAction(({ id, ...reply }: HelpReply & { id: string }) => reviewService.replyToHelp(id, reply));
