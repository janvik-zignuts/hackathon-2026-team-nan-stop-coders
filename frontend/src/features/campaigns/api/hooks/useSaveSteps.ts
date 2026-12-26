import { useQueryClient } from '@tanstack/react-query';

import type { Campaign, PositionRounds, RoundContent, RoundInput } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignQueries } from '../campaignsQueries';
import { campaignsService } from '../campaignsService';

type Rounds = {
  jobId: string;
  steps: RoundInput[];
  /** For each round, in the same order: its whole content when that changed, or null. */
  contents: (RoundContent | null)[];
};

/** After the rounds, saves the content that changed: the API has it apart, for a saved round. Null when nothing changed. */
async function saveContents(campaign: Campaign, { jobId, contents }: Rounds): Promise<PositionRounds | null> {
  const steps = campaign.jobs.find((job) => job.job_id === jobId)?.steps ?? [];
  let updated_at = campaign.setup?.updated_at ?? '';
  let answer: PositionRounds | null = null;
  for (const [index, step] of steps.entries()) {
    const content = contents[index];
    if (!content) continue;
    // One after the other, because each needs the version of the answer before it.
    answer = await campaignsService.saveContent(step.id, { content, updated_at });
    updated_at = answer.campaign_updated_at;
  }
  return answer;
}

const withRounds = (campaign: Campaign, { job_id, rounds, campaign_updated_at }: PositionRounds): Campaign => ({
  ...campaign,
  setup: campaign.setup && { ...campaign.setup, updated_at: campaign_updated_at },
  jobs: campaign.jobs.map((job) => (job.job_id === job_id ? { ...job, steps: rounds } : job)),
});

export function useSaveSteps(id: string) {
  const client = useQueryClient();
  return useCampaignMutation(id, async (values: Rounds, updated_at) => {
    const saved = await campaignsService.saveSteps(id, values.jobId, { updated_at, steps: values.steps });
    try {
      const answer = await saveContents(saved, values);
      if (!answer) return saved;
      // The form reads the content from here, so it must not be older than the rounds.
      const { queryKey } = campaignQueries.rounds(id, values.jobId);
      await client.cancelQueries({ queryKey });
      client.setQueryData(queryKey, answer);
      return withRounds(saved, answer);
    } catch (error) {
      // The rounds are saved already, so the next try needs the new version.
      void client.invalidateQueries({ queryKey: campaignQueries.detail(id).queryKey });
      throw error;
    }
  });
}
