import { useQuery } from '@tanstack/react-query';

import { interviewQueries } from '../interviewQueries';

export const useOpenedInvitation = (token: string) => useQuery(interviewQueries.opened(token));
