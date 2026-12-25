import type { SkillRating } from '../../types';
import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useRate = (applicationId: string) =>
  useReportMutation(applicationId, (ratings: SkillRating[]) => reportsService.rate(applicationId, ratings));
