import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useDiscussions = (id: string) => useQuery(reportQueries.discussions(id));
