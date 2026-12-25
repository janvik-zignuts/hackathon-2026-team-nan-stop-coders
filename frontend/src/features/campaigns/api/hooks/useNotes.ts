import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';
import type { PageParams } from '../reviewService';

export const useNotes = (id: string, params: PageParams) => useQuery(reviewQueries.notes(id, params));
