import { useQuery } from '@tanstack/react-query';

import { interviewQueries } from '../interviewQueries';

export const useInterview = () => useQuery(interviewQueries.info());
