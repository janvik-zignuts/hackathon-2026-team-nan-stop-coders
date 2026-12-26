import { useMutation } from '@tanstack/react-query';

import type { UploadInput } from '../../types';
import { campaignPeopleService } from '../campaignPeopleService';
import { useReloadPeople } from './useReloadPeople';

/** Adds one person or a whole list. */
export function useAddPeople(campaignId: string) {
  const reloadPeople = useReloadPeople(campaignId);
  return useMutation({
    mutationFn: (input: UploadInput) => campaignPeopleService.addList(campaignId, input),
    onSettled: reloadPeople,
  });
}
