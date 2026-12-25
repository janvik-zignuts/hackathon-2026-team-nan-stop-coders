import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useProctoringOptions = () => useQuery(voiceInterviewQueries.proctoringOptions());
