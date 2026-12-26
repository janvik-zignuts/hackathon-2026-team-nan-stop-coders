import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useIntegrity = (id: string) => useQuery(voiceInterviewQueries.integrity(id));
