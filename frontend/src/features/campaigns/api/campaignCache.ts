import { useMutation, useQueryClient, type QueryClient } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';
import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

import { toOpeningWords } from '../display';
import type { AddedPosition, Campaign, PositionRounds } from '../types';
import { campaignQueries } from './campaignsQueries';

const CHANGED =
  'Someone else changed this. We loaded the latest version and kept what you entered. Check it, then save again.';

/** Every change of a campaign returns the whole campaign. Keeps it, and refreshes what is worked out from it. */
export async function storeCampaign(client: QueryClient, campaign: Campaign) {
  const { queryKey } = campaignQueries.detail(campaign.id);
  // An older answer that is still on its way must not replace this one, or the next save would be refused.
  await client.cancelQueries({ queryKey, exact: true });
  client.setQueryData(queryKey, campaign);
  void client.invalidateQueries({ queryKey: [...queryKey, 'missing'] });
  void client.invalidateQueries({ queryKey: [...queryKey, 'notice'] });
  void client.invalidateQueries({ queryKey: [...queryKey, 'rounds'] });
  void client.invalidateQueries({ queryKey: campaignQueries.progress(campaign.id).queryKey });
  void client.invalidateQueries({ queryKey: CAMPAIGN_KEYS.lists });
  void client.invalidateQueries({ queryKey: CAMPAIGN_KEYS.dashboard });
  void client.invalidateQueries({ queryKey: ['jobs'] });
}

const withOpeningWords = (error: ApiError) =>
  new ApiError(
    error.status,
    toOpeningWords(error.message),
    Object.fromEntries(Object.entries(error.fieldErrors).map(([field, text]) => [field, toOpeningWords(text)])),
    error.requestId,
    error.data,
  );

/** Changes of the rounds return only the rounds. Keeps them with their new version, and loads the campaign again. */
async function storeRounds(client: QueryClient, id: string, rounds: PositionRounds) {
  const { queryKey } = campaignQueries.detail(id);
  await client.cancelQueries({ queryKey });
  client.setQueryData(campaignQueries.rounds(id, rounds.job_id).queryKey, rounds);
  client.setQueryData(queryKey, (campaign) =>
    campaign?.setup ? { ...campaign, setup: { ...campaign.setup, updated_at: rounds.campaign_updated_at } } : campaign,
  );
  void client.invalidateQueries({ queryKey, exact: true });
  void client.invalidateQueries({ queryKey: campaignQueries.missing(id).queryKey });
  void client.invalidateQueries({ queryKey: CAMPAIGN_KEYS.questions(id) });
  // Finalising makes an opening ready.
  void client.invalidateQueries({ queryKey: ['jobs'] });
}

/**
 * One change of a campaign. Changes of the same campaign wait for each other, and each sends the `updated_at`
 * of the answer before it. After a 409 the latest version is loaded before the error is shown.
 */
function useSetupMutation<V, R>(
  id: string,
  send: (variables: V, updatedAt: string) => Promise<R>,
  store: (client: QueryClient, answer: R) => Promise<void>,
) {
  const client = useQueryClient();
  return useMutation({
    scope: { id: `campaign-${id}` },
    mutationFn: async (variables: V) => {
      const query = campaignQueries.detail(id);
      const updatedAt = client.getQueryData(query.queryKey)?.setup?.updated_at;
      if (!updatedAt) throw new Error('This page is not loaded yet. Please try again.');
      try {
        return await send(variables, updatedAt);
      } catch (error) {
        if (!(error instanceof ApiError)) throw error;
        if (error.status === 409) {
          const latest = await client.fetchQuery({ ...query, staleTime: 0 }).catch(() => null);
          void client.invalidateQueries({ queryKey: campaignQueries.missing(id).queryKey });
          void client.invalidateQueries({ queryKey: CAMPAIGN_KEYS.detail(id) });
          if (latest?.setup && latest.setup.updated_at !== updatedAt) {
            throw new ApiError(409, CHANGED, {}, error.requestId, error.data);
          }
        }
        throw withOpeningWords(error);
      }
    },
    onSuccess: (answer) => store(client, answer),
  });
}

export const useCampaignMutation = <V>(id: string, send: (variables: V, updatedAt: string) => Promise<Campaign>) =>
  useSetupMutation(id, send, storeCampaign);

export const useRoundsMutation = <V>(id: string, send: (variables: V, updatedAt: string) => Promise<PositionRounds>) =>
  useSetupMutation(id, send, (client, rounds) => storeRounds(client, id, rounds));

export const useAddPositionMutation = <V>(
  id: string,
  send: (variables: V, updatedAt: string) => Promise<AddedPosition>,
) => useSetupMutation(id, send, (client, { campaign }) => storeCampaign(client, campaign));

/** Asks AI for something. The rounds or the campaign then say which background job to follow. */
export function useAskAi(id: string, ask: (replaceEdits: boolean) => Promise<unknown>) {
  const client = useQueryClient();
  return useMutation({
    scope: { id: `campaign-${id}` },
    mutationFn: async (replaceEdits: boolean) => {
      try {
        return await ask(replaceEdits);
      } catch (error) {
        throw error instanceof ApiError ? withOpeningWords(error) : error;
      }
    },
    onSuccess: () => client.invalidateQueries({ queryKey: CAMPAIGN_KEYS.detail(id) }),
  });
}
