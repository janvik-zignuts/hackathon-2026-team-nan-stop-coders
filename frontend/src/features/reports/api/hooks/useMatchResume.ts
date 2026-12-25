import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useMatchResume = (applicationId: string) =>
  useReportMutation(applicationId, () => reportsService.matchResume(applicationId));
