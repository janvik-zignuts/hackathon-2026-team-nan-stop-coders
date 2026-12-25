import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useResendMessage = (applicationId: string) =>
  useReportMutation(applicationId, reportsService.resendMessage);
