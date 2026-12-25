import { useMutation } from '@tanstack/react-query';

import type { WorkTaskContent } from '../../types';
import { useRoundsMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useSaveWorkTask = (campaignId: string, stepId: string) =>
  useRoundsMutation(campaignId, (content: WorkTaskContent, updated_at) =>
    campaignsService.saveContent(stepId, { content, updated_at }),
  );

/** Keeps a file for the candidates. It belongs to the task once the task is saved with it. */
export const useUploadTaskFile = () => useMutation({ mutationFn: campaignsService.uploadTaskFile });
