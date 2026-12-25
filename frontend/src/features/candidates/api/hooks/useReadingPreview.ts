import { useQuery } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';

export const useReadingPreview = (id: string, isReady: boolean) =>
  useQuery(candidateQueries.readingPreview(id, isReady));
