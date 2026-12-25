import { reportsService } from '../reportsService';
import { useReportAction } from './useReportAction';

export const useMakeAgain = () => useReportAction(reportsService.makeAgain);
