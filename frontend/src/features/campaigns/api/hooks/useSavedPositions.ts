import { useQuery } from '@tanstack/react-query';

import type { SavedPositionQuery } from '../../types';
import { campaignQueries } from '../campaignsQueries';

export const useSavedPositions = (query: SavedPositionQuery) => useQuery(campaignQueries.savedPositions(query));
