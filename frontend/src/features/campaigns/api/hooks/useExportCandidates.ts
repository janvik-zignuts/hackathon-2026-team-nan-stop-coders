import { useMutation } from '@tanstack/react-query';

import { campaignsService } from '../campaignsService';

export const useExportCandidates = () => useMutation({ mutationFn: campaignsService.exportCandidates });
