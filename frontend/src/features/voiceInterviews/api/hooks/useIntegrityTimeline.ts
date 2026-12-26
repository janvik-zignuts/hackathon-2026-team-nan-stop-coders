import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useIntegrityTimeline = (id: string) => useQuery(voiceInterviewQueries.integrityTimeline(id));
