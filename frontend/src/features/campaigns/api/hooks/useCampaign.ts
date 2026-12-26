import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

/** Idle while there is no ID. */
export const useCampaign = (id: string | null) =>
  useQuery({ ...campaignQueries.detail(id ?? ''), enabled: id !== null });
