import type { TemplateStep } from '../../types';
import { campaignsService } from '../campaignsService';
import { withApproval } from '../withApproval';
import { useCampaignChange } from './useCampaignChange';
import { useLatestVersion } from './useLatestVersion';

export function useSaveSteps(id: string, jobId: string, updatedAt: string, approvesOnSave: boolean) {
  const latest = useLatestVersion(id);
  return useCampaignChange((steps: TemplateStep[]) => {
    const save = campaignsService.saveSteps(id, jobId, latest(updatedAt), steps);
    const isFull = steps.reduce((sum, step) => sum + step.weight, 0) === 100;
    return approvesOnSave && isFull ? withApproval(save, 'steps', jobId) : save;
  });
}
