import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useReviewerOptions = (id: string) => useQuery(campaignQueries.reviewerOptions(id));
