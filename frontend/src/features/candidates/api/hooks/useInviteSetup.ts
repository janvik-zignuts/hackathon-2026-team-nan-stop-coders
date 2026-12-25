import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useInviteSetup = (id: string) => useQuery(candidateQueries.inviteSetup(id));
