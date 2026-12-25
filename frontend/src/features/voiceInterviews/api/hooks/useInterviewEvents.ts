import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useInterviewEvents = (id: string) => useQuery(voiceInterviewQueries.events(id));
