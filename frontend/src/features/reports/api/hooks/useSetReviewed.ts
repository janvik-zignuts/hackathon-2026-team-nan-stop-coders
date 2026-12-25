import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useSetReviewed = (applicationId: string) =>
  useReportMutation(applicationId, (reviewed: boolean) => reportsService.setReviewed(applicationId, reviewed));
