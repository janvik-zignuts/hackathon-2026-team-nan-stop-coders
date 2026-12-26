import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

import type { BoardQuery, CampaignPerson, PeopleQuery, ResultsQuery } from '../types';
import { campaignPeopleService } from './campaignPeopleService';

const MATCH_POLL_MS = 5_000;
const STOP_POLLING_MS = 3 * 60_000;

/** After new resumes, asks again until each shown person has a match, for 3 minutes at most. */
function getMatchPoll(resumesSavedAt: number | null, people: CampaignPerson[] | undefined): number | false {
  if (resumesSavedAt === null || Date.now() - resumesSavedAt > STOP_POLLING_MS) return false;
  return !!people?.some((person) => person.has_resume && person.resume_match_score === null) && MATCH_POLL_MS;
}

export const campaignPeopleQueries = {
  list: (campaignId: string, query: PeopleQuery, resumesSavedAt: number | null, isShown: boolean) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.people(campaignId), 'list', query],
      queryFn: isShown ? ({ signal }) => campaignPeopleService.list(campaignId, query, { signal }) : skipToken,
      placeholderData: keepPreviousData,
      refetchInterval: ({ state }) => getMatchPoll(resumesSavedAt, state.data?.items),
    }),

  board: (campaignId: string, query: BoardQuery, resumesSavedAt: number | null, isShown: boolean) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.people(campaignId), 'board', query],
      queryFn: isShown ? ({ signal }) => campaignPeopleService.board(campaignId, query, { signal }) : skipToken,
      placeholderData: keepPreviousData,
      refetchInterval: ({ state }) =>
        getMatchPoll(
          resumesSavedAt,
          state.data?.columns.flatMap(({ items }) => items),
        ),
    }),

  results: (campaignId: string, query: ResultsQuery, isShown: boolean) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.results(campaignId), query],
      queryFn: isShown ? ({ signal }) => campaignPeopleService.results(campaignId, query, { signal }) : skipToken,
      placeholderData: keepPreviousData,
    }),
};
