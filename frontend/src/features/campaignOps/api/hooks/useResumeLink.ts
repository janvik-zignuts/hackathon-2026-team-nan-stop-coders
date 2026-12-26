import { useMutation } from '@tanstack/react-query';

import { campaignsService } from '../campaignsService';

export const useResumeLink = () => useMutation({ mutationFn: campaignsService.resumeLink });
