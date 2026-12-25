import type { DecisionRequest } from '../../types';
import { reportsService } from '../reportsService';
import { useReportAction } from './useReportAction';

export const useDecide = (id: string) =>
  useReportAction((decision: DecisionRequest) => reportsService.decide(id, decision));
