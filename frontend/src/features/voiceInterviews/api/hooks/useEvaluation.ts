import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useEvaluation = (id: string) => useQuery(voiceInterviewQueries.evaluation(id));
