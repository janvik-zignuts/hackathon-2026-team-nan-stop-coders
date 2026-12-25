import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useAddNote = (applicationId: string) =>
  useReportMutation(applicationId, (body: string) => reportsService.addNote(applicationId, body));
