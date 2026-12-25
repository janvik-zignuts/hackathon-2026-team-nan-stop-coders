import { useQuery } from '@tanstack/react-query';

import { questionQueries } from '../questionsQueries';

export const useQuestions = (campaignId: string, jobId: string) => useQuery(questionQueries.list(campaignId, jobId));
