import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useHiringState = (applicationId: string, isEnabled: boolean) =>
  useQuery(voiceInterviewQueries.hiringState(applicationId, isEnabled));
