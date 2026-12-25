import { keepPreviousData, queryOptions, type QueryClient } from '@tanstack/react-query';

import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

import type { CampaignForQuestions, CampaignVersion } from '../types';
import { questionsService, type SavedQuestionListParams } from './questionsService';

export const questionQueries = {
  list: (campaignId: string, jobId: string) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.questions(campaignId), jobId],
      queryFn: ({ signal }) => questionsService.list(campaignId, jobId, { signal }),
    }),
  /** The same key and answer as the campaign's own page, so the two share one request. */
  campaign: (campaignId: string) =>
    queryOptions({
      queryKey: CAMPAIGN_KEYS.detail(campaignId),
      queryFn: ({ signal }) => questionsService.getCampaign(campaignId, { signal }),
    }),
  saved: () => ['saved-questions'] as const,
  savedList: (params: SavedQuestionListParams) =>
    queryOptions({
      queryKey: [...questionQueries.saved(), 'list', params],
      queryFn: ({ signal }) => questionsService.listSaved(params, { signal }),
      placeholderData: keepPreviousData,
    }),
};

/**
 * Call it in `onSettled`, so also after an error: a 409 or 404 means that the list is out of date.
 * The new `updated_at` is stored at once. A setup save made before the campaign is loaded again would otherwise
 * send the old one and be refused.
 */
export function refreshQuestions(queryClient: QueryClient, campaignId: string, changed?: CampaignVersion) {
  if (changed) {
    queryClient.setQueryData<CampaignForQuestions>(CAMPAIGN_KEYS.detail(campaignId), (campaign) =>
      campaign?.setup
        ? { ...campaign, setup: { ...campaign.setup, updated_at: changed.campaign_updated_at } }
        : campaign,
    );
  }
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.questions(campaignId) }),
    queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.detail(campaignId) }),
  ]);
}
