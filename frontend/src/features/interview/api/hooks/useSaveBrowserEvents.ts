import { useMutation } from '@tanstack/react-query';

import { CANDIDATE } from '../interviewQueries';
import { interviewService } from '../interviewService';

export const useSaveBrowserEvents = () => useMutation({ meta: CANDIDATE, mutationFn: interviewService.saveEvents });
