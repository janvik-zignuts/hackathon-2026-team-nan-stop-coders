import type { SkillInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { withApproval } from '../withApproval';
import { useCampaignChange } from './useCampaignChange';
import { useLatestVersion } from './useLatestVersion';

export function useSaveSkills(id: string, jobId: string, updatedAt: string, approvesOnSave: boolean) {
  const latest = useLatestVersion(id);
  return useCampaignChange((skills: SkillInput[]) => {
    const save = campaignsService.saveSkills(id, jobId, latest(updatedAt), skills);
    // Only a full set of shares can be approved.
    const isFull = skills.reduce((sum, skill) => sum + skill.weight, 0) === 100;
    return approvesOnSave && isFull ? withApproval(save, 'skills', jobId) : save;
  });
}
