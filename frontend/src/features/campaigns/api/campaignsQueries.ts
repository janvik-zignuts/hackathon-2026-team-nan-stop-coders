import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import { followJob } from '@/lib/api/followJob';
import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

import type { CampaignListQuery, DiscussionTopicQuery, SavedPositionQuery } from '../types';
import { campaignsService } from './campaignsService';

// What belongs to one campaign sits under its detail key, so a change of the questions refreshes it too.
export const campaignQueries = {
  list: (filters: CampaignListQuery) => {
    const query = { ...filters, search: filters.search.trim() };
    return queryOptions({
      queryKey: [...CAMPAIGN_KEYS.lists, query],
      queryFn: ({ signal }) => campaignsService.list(query, { signal }),
      placeholderData: keepPreviousData, // keeps the old page visible while the next loads
    });
  },
  detail: (id: string) =>
    queryOptions({
      queryKey: CAMPAIGN_KEYS.detail(id),
      queryFn: ({ signal }) => campaignsService.detail(id, { signal }),
    }),
  missing: (id: string) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.detail(id), 'missing'],
      queryFn: ({ signal }) => campaignsService.missing(id, { signal }),
    }),
  notice: (id: string, jobId: string) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.detail(id), 'notice', jobId],
      queryFn: ({ signal }) => campaignsService.notice(id, jobId, { signal }),
    }),
  reviewerOptions: (id: string) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.detail(id), 'reviewer-options'],
      queryFn: ({ signal }) => campaignsService.reviewerOptions(id, { signal }),
    }),
  qr: (id: string) =>
    queryOptions({
      queryKey: ['campaigns', 'qr', id],
      queryFn: ({ signal }) => campaignsService.qr(id, { signal }),
      staleTime: Infinity, // the link never changes
    }),
  progress: (id: string) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.people(id), 'progress'],
      queryFn: ({ signal }) => campaignsService.progress(id, { signal }),
    }),
  savedPositions: (query: SavedPositionQuery) =>
    queryOptions({
      queryKey: ['jobs', 'list', 'for-campaign', query],
      queryFn: ({ signal }) => campaignsService.savedPositions(query, { signal }),
      placeholderData: keepPreviousData,
      staleTime: 0, // openings change in another tab, so coming back must load them again
    }),
  discussionTopics: (query: DiscussionTopicQuery) =>
    queryOptions({
      queryKey: ['discussion-topics', 'for-round', query],
      queryFn: ({ signal }) => campaignsService.discussionTopics(query, { signal }),
      placeholderData: keepPreviousData,
    }),
  projectKits: () =>
    queryOptions({
      queryKey: ['project-kits'],
      queryFn: ({ signal }) => campaignsService.projectKits({ signal }),
    }),
  savedPosition: (id: string) =>
    queryOptions({
      queryKey: ['jobs', 'for-campaign', id],
      queryFn: ({ signal }) => campaignsService.savedPosition(id, { signal }),
      staleTime: 0,
    }),
  openingSetup: (id: string | null) =>
    queryOptions({
      queryKey: ['jobs', 'setup', id],
      queryFn: id === null ? skipToken : ({ signal }) => campaignsService.openingSetup(id, { signal }),
    }),
  /** Under the campaign's key, so that every change of the campaign or its questions refreshes it too. */
  rounds: (id: string, jobId: string) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.detail(id), 'rounds', jobId],
      queryFn: ({ signal }) => campaignsService.rounds(id, jobId, { signal }),
    }),
  /** Waits for work of AI, then loads the campaign and its questions again. Null: nothing to wait for. */
  aiJob: (id: string, backgroundJobId: string | null) =>
    queryOptions({
      queryKey: ['campaigns', 'ai-job', id, backgroundJobId],
      queryFn:
        backgroundJobId === null
          ? skipToken
          : async ({ signal, client }) => {
              const result = await followJob(backgroundJobId, signal);
              await Promise.all([
                client.invalidateQueries({ queryKey: CAMPAIGN_KEYS.detail(id) }),
                client.invalidateQueries({ queryKey: CAMPAIGN_KEYS.questions(id) }),
              ]);
              return result;
            },
      staleTime: Infinity,
    }),
};
