import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';

export const useInterviewWindow = (id: string) => useQuery(reviewQueries.interviewWindow(id));
