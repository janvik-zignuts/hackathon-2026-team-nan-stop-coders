import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';

export const useAnswers = (id: string) => useQuery(reviewQueries.answers(id));
