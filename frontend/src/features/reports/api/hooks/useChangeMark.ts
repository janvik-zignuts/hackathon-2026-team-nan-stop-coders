import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useChangeMark = (applicationId: string) =>
  useReportMutation(applicationId, reportsService.changeMark, { withAnswers: true });
