import type { DecisionBody } from '../../types';
import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useDecide = (applicationId: string) =>
  useReportMutation(applicationId, (body: DecisionBody) => reportsService.decide(applicationId, body));
