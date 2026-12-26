import { useQueries } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

/** One request for each report, because the API has no list of them. Give it only the ones on screen. */
export const useReports = (ids: readonly string[]) =>
  useQueries({ queries: ids.map((id) => reportQueries.detail(id)) });
