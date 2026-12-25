import type { SkillInput } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useSaveSkills = (id: string) =>
  useCampaignMutation(id, ({ jobId, skills }: { jobId: string; skills: SkillInput[] }, updated_at) =>
    campaignsService.saveSkills(id, jobId, { updated_at, skills }),
  );
