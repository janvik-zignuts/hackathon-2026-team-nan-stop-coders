import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';

import { campaignPeopleService } from '../campaignPeopleService';
import { useReloadPeople } from './useReloadPeople';

export function useUploadResumes(campaignId: string) {
  const reloadPeople = useReloadPeople(campaignId);
  const [sent, setSent] = useState(0);
  const mutation = useMutation({
    mutationFn: (files: readonly File[]) => {
      setSent(0);
      return campaignPeopleService.uploadResumes(campaignId, files, setSent);
    },
    onSuccess: ({ files }) => {
      if (files.some(({ status }) => status === 'saved')) return reloadPeople();
    },
  });
  return { ...mutation, sent };
}
