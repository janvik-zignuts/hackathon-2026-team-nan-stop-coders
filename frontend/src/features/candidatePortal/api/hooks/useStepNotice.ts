import { useQuery } from '@tanstack/react-query';

import { attemptQueries } from '../attemptQueries';

export const useStepNotice = (stepId: string) => useQuery(attemptQueries.notice(stepId));
