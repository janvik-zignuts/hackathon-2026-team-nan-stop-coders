import { useQuery } from '@tanstack/react-query';

import { attemptQueries } from '../attemptQueries';

export const useOwnWarnings = (id: string) => useQuery(attemptQueries.warnings(id));
