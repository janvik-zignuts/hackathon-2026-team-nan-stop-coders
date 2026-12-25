import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useInvitationLink = (applicationId: string, invitationId: string) =>
  useQuery(voiceInterviewQueries.invitationLink(applicationId, invitationId));
