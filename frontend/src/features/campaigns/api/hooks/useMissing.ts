import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

/** What blocks publishing. The API only checks a draft. */
export const useMissing = (id: string, enabled: boolean) => useQuery({ ...campaignQueries.missing(id), enabled });
