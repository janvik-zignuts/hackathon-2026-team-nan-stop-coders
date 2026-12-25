import { useQuery } from '@tanstack/react-query';

import type { CampaignForQuestions } from '../../types';
import { questionQueries } from '../questionsQueries';

/** The skills and rounds of one position. */
export const useQuestionSetup = (campaignId: string, jobId: string) =>
  useQuery({
    ...questionQueries.campaign(campaignId),
    select: ({ status, jobs, setup }: CampaignForQuestions) => {
      const position = jobs.find((item) => item.job_id === jobId);
      const job = setup?.jobs.find((item) => item.job_id === jobId);
      return {
        skills: job?.skills ?? [],
        rounds: (position?.steps ?? []).filter(({ kind }) => kind === 'test' || kind === 'interview'),
        /** Candidates can already apply, so AI may not replace anything. */
        isLive: status !== 'draft' && position?.status === 'active',
        isFinalised: !!job?.finalised_at,
        isPrepared: job?.suggestions_simulated ?? false,
      };
    },
  });
