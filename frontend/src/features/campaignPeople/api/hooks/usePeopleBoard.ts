import { useQuery } from '@tanstack/react-query';

import type { BoardQuery } from '../../types';
import { campaignPeopleQueries } from '../campaignPeopleQueries';

export const usePeopleBoard = (
  campaignId: string,
  query: BoardQuery,
  resumesSavedAt: number | null,
  isShown: boolean,
) => useQuery(campaignPeopleQueries.board(campaignId, query, resumesSavedAt, isShown));
