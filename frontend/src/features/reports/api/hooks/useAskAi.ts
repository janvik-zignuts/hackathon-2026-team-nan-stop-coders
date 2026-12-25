import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useAskAi = (applicationId: string) =>
  useReportMutation(applicationId, () => reportsService.askAi(applicationId));
