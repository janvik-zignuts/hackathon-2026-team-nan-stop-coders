import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useLeaveOut = (applicationId: string) =>
  useReportMutation(applicationId, (body: { step_id: string; reason: string }) =>
    reportsService.leaveOut(applicationId, body),
  );
