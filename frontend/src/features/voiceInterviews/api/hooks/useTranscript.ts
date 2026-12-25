import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useTranscript = (id: string) => useQuery(voiceInterviewQueries.transcript(id));
