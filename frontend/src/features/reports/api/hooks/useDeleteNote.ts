import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useDeleteNote = (applicationId: string) => useReportMutation(applicationId, reportsService.deleteNote);
