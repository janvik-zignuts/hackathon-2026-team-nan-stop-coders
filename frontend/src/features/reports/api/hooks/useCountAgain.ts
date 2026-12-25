import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useCountAgain = (applicationId: string) =>
  useReportMutation(applicationId, (stepId: string) => reportsService.countAgain(applicationId, stepId));
