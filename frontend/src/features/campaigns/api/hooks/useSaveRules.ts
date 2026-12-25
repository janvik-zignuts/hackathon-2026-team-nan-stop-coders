import type { RulesInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { withApproval } from '../withApproval';
import { useCampaignChange } from './useCampaignChange';
import { useLatestVersion } from './useLatestVersion';

export function useSaveRules(id: string, approvesOnSave: boolean) {
  const latest = useLatestVersion(id);
  return useCampaignChange((rules: RulesInput) => {
    const save = campaignsService.saveRules(id, { ...rules, updated_at: latest(rules.updated_at) });
    return approvesOnSave ? withApproval(save, 'rules') : save;
  });
}
