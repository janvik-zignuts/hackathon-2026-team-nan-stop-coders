import { useMutation } from '@tanstack/react-query';

import { jobsService } from '../jobsService';

export const useReadJobDescription = () => useMutation({ mutationFn: jobsService.readDescription });
