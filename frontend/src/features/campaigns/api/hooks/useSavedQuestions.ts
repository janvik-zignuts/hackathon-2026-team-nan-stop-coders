import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';
import type { SavedQuestionParams } from '../campaignsService';

export const useSavedQuestions = (params: SavedQuestionParams) => useQuery(campaignQueries.savedQuestions(params));
