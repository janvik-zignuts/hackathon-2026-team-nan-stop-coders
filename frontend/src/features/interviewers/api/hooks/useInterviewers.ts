import { useQuery } from '@tanstack/react-query';

import { interviewerQueries } from '../interviewersQueries';

export const useInterviewers = () => useQuery(interviewerQueries.list());
