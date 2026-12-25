import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useQuestions = (id: string, jobId: string) => useQuery(campaignQueries.questions(id, jobId));
