import { useQueryClient } from '@tanstack/react-query';

import { getAiDiscussionChange, type AiDiscussionOutput } from '../../schema';
import type { Campaign, PositionRounds, RoundInput } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignQueries } from '../campaignsQueries';
import { campaignsService } from '../campaignsService';

type Rounds = {
  jobId: string;
  steps: RoundInput[];
  /** For each round, in the same order. Null: it has no discussion with AI people. */
  discussions: (AiDiscussionOutput | null)[];
};

/** Saves the rounds, then the AI discussions that changed: the API has them in the interview setup of a saved round. */
async function saveDiscussions(campaign: Campaign, { jobId, discussions }: Rounds): Promise<Campaign> {
  const steps = campaign.jobs.find((job) => job.job_id === jobId)?.steps ?? [];
  let updated_at = campaign.setup?.updated_at ?? '';
  let answer: PositionRounds | undefined;
  for (const [index, discussion] of discussions.entries()) {
    const step = steps[index];
    if (!discussion || !step?.interview_setup) continue;
    const change = getAiDiscussionChange(discussion, step.interview_setup.group_discussion ?? null);
    if (!change) continue;
    // One after the other, because each needs the version of the answer before it.
    answer = await campaignsService.saveInterviewers(step.id, {
      ...step.interview_setup,
      group_discussion: change,
      updated_at,
    });
    updated_at = answer.campaign_updated_at;
  }
  if (!answer || !campaign.setup) return campaign;
  const { rounds } = answer;
  return {
    ...campaign,
    setup: { ...campaign.setup, updated_at },
    jobs: campaign.jobs.map((job) => (job.job_id === jobId ? { ...job, steps: rounds } : job)),
  };
}

export function useSaveSteps(id: string) {
  const client = useQueryClient();
  return useCampaignMutation(id, async (values: Rounds, updated_at) => {
    const saved = await campaignsService.saveSteps(id, values.jobId, { updated_at, steps: values.steps });
    try {
      return await saveDiscussions(saved, values);
    } catch (error) {
      // The rounds are saved already, so the next try needs the new version.
      void client.invalidateQueries({ queryKey: campaignQueries.detail(id).queryKey });
      throw error;
    }
  });
}
