import { useMutation } from '@tanstack/react-query';

import type { UploadInput } from '../../types';
import { campaignPeopleService } from '../campaignPeopleService';

export const useCheckPeopleList = (campaignId: string) =>
  useMutation({ mutationFn: (input: UploadInput) => campaignPeopleService.checkList(campaignId, input) });
