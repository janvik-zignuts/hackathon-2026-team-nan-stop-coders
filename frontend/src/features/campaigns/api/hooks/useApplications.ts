import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';
import type { ApplicationListParams } from '../campaignsService';

export const useApplications = (id: string, params: ApplicationListParams) =>
  useQuery(campaignQueries.applications(id, params));
