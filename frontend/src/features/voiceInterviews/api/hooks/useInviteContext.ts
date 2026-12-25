import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useInviteContext = (applicationId: string, isEnabled: boolean) =>
  useQuery(voiceInterviewQueries.inviteContext(applicationId, isEnabled));
