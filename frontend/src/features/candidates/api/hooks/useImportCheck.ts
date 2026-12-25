import { useQuery } from '@tanstack/react-query';

import type { ImportRow } from '../../types';
import { candidateQueries } from '../candidatesQueries';

export const useImportCheck = (rows: readonly ImportRow[]) => useQuery(candidateQueries.importCheck(rows));
