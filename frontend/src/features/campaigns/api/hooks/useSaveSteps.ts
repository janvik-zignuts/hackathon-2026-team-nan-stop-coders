import { useQueryClient } from '@tanstack/react-query';

import { getAiDiscussionChange, type AiDiscussionOutput } from '../../schema';
import type { Campaign, PositionRounds, RoundInput, WorkTaskContent } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignQueries } from '../campaignsQueries';
import { campaignsService } from '../campaignsService';

type Rounds = {
  jobId: string;
  steps: RoundInput[];
  /** For each round, in the same order. Null: it has no discussion with AI people. */
  discussions: (AiDiscussionOutput | null)[];
  /** For each round, in the same order: the whole work task when it changed, or null. */
  tasks: (WorkTaskContent | null)[];
};

/**
 * After the rounds, saves the AI discussions and work tasks that changed: the API has them in the interview setup and
 * in the content of a saved round. Null when nothing changed.
 */
async function saveDetails(campaign: Campaign, { jobId, discussions, tasks }: Rounds): Promise<PositionRounds | null> {
  const steps = campaign.jobs.find((job) => job.job_id === jobId)?.steps ?? [];
  let updated_at = campaign.setup?.updated_at ?? '';
  let answer: PositionRounds | null = null;
  for (const [index, step] of steps.entries()) {
    const task = tasks[index];
    if (task) {
      answer = await campaignsService.saveContent(step.id, { content: task, updated_at });
      updated_at = answer.campaign_updated_at;
      continue;
    }
    const discussion = discussions[index];
    if (!discussion || !step.interview_setup) continue;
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
      const answer = await saveDetails(saved, values);
      if (!answer) return saved;
      // The form reads the work tasks from here, so they must not be older than the rounds.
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
