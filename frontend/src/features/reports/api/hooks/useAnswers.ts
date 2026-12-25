import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useAnswers = (id: string) => useQuery(reportQueries.answers(id));
