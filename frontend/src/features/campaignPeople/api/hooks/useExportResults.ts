import { useMutation } from '@tanstack/react-query';

import { campaignPeopleService } from '../campaignPeopleService';

export const useExportResults = (campaignId: string) =>
  useMutation({ mutationFn: () => campaignPeopleService.exportCsv(campaignId) });
