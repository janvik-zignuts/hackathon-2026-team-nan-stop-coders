import { reportsService } from '../reportsService';
import { useReportAction } from './useReportAction';

export const useMarkReviewed = () => useReportAction(reportsService.markReviewed);
