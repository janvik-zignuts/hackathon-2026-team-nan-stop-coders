import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useRecordings = (applicationId: string) => useQuery(voiceInterviewQueries.recordings(applicationId));
