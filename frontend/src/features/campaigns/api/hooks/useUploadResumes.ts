import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useUploadResumes = (id: string) =>
  useCampaignAction((files: File[]) => campaignsService.uploadResumes(id, files));
