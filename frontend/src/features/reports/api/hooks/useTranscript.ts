import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useTranscript = (candidateId: string) => useQuery(reportQueries.transcript(candidateId));
