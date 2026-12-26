import { useMutation, useQueryClient, type QueryKey } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

/** Of the features `candidates` and `voiceInterviews`. Not the transcript: each read of it is recorded. */
const isAboutPerson = ([feature, part]: QueryKey) =>
  feature === 'candidates' ||
  (feature === 'voiceInterviews' && (part === 'invitation' || part === 'hiringState' || part === 'list'));

/**
 * A change that does not answer with the campaign: questions, decisions, added people.
 * Everything about campaigns and the person is read again, also after a refusal, which often means the screen is out of date.
 */
export function useCampaignAction<V, R>(action: (variables: V) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: campaignQueries.all() }),
        queryClient.invalidateQueries({ predicate: ({ queryKey }) => isAboutPerson(queryKey) }),
      ]),
  });
}
