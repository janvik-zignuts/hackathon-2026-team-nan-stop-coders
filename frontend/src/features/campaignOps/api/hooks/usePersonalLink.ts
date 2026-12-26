import { useMutation } from '@tanstack/react-query';

import { campaignsService } from '../campaignsService';

export const usePersonalLink = () => useMutation({ mutationFn: campaignsService.personalLink });
