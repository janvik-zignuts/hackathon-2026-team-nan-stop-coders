import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useVoiceInterviews = (applicationId: string) => useQuery(voiceInterviewQueries.list(applicationId));
