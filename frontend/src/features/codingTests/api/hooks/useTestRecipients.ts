import { useQuery } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';

export const useTestRecipients = () => useQuery(codingTestQueries.recipients());
