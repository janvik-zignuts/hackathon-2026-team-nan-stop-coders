import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useScreenSetup = (id: string) => useQuery(candidateQueries.screenSetup(id));
