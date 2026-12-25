import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useEndAttempt = (applicationId: string) => useReportMutation(applicationId, reportsService.endAttempt);
