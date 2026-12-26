import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

/** Everyone who has a report, or will get one after their last round. */
export const useReportPeople = () => useQuery(reportQueries.people());
