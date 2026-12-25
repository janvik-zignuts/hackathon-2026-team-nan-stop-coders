import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useAcceptAnyway = (applicationId: string) =>
  useReportMutation(applicationId, (reason: string) => reportsService.acceptAnyway(applicationId, reason));
