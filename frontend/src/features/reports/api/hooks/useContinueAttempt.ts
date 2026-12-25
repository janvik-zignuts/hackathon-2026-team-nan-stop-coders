import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useContinueAttempt = (applicationId: string) =>
  useReportMutation(applicationId, reportsService.continueAttempt);
