import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useResumeQuestions = (applicationId: string) => useQuery(reportQueries.resumeQuestions(applicationId));
