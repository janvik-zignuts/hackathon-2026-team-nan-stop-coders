import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useReplyToHelp = (applicationId: string) => useReportMutation(applicationId, reportsService.replyToHelp);
