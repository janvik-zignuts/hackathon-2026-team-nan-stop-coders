import { useQuery } from '@tanstack/react-query';

import { attemptQueries } from '../attemptQueries';

export const useContact = (id: string) => useQuery(attemptQueries.contact(id));
