import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useReviewWarning = (applicationId: string) =>
  useReportMutation(applicationId, reportsService.reviewWarning);
