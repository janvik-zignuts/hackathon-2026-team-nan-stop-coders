import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useReadings = (ids: readonly string[]) => useQuery(candidateQueries.readings(ids));
