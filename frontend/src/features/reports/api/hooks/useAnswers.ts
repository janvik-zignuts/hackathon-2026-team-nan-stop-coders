import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useAnswers = (applicationId: string) => useQuery(reportQueries.answers(applicationId));
