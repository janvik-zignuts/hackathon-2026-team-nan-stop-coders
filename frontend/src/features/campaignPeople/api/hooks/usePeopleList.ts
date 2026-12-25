import { useQuery } from '@tanstack/react-query';

import type { PeopleQuery } from '../../types';
import { campaignPeopleQueries } from '../campaignPeopleQueries';

export const usePeopleList = (
  campaignId: string,
  query: PeopleQuery,
  resumesSavedAt: number | null,
  isShown: boolean,
) => useQuery(campaignPeopleQueries.list(campaignId, query, resumesSavedAt, isShown));
