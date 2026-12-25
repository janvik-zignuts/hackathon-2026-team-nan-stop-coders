import { useQueries, useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useRounds = (id: string, jobId: string) => useQuery(campaignQueries.rounds(id, jobId));

/** Null: AI is not working on anything. */
export const useFollowAi = (id: string, backgroundJobId: string | null) =>
  useQuery(campaignQueries.aiJob(id, backgroundJobId));

/** For several at once, without waiting for the result here. */
export const useFollowAllAi = (id: string, backgroundJobIds: string[]) =>
  useQueries({ queries: backgroundJobIds.map((jobId) => campaignQueries.aiJob(id, jobId)) });
