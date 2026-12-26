import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';
import type { BoardParams } from '../campaignsService';

export const useBoard = (id: string, params: BoardParams) => useQuery(campaignQueries.board(id, params));
