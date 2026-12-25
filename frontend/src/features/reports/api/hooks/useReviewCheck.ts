import type { CheckReview, ReportCheck } from '../../types';
import { reportsService } from '../reportsService';
import { useReportAction } from './useReportAction';

type Variables = { check: ReportCheck; review: CheckReview; note: string };

/** Browser warnings and voice events are one list on the page, but two endpoints. */
export const useReviewCheck = () =>
  useReportAction(({ check, review, note }: Variables) =>
    check.source === 'voice_event' && check.session_id
      ? reportsService.reviewVoiceEvent(check.session_id, check.id, review, note)
      : reportsService.reviewWarning(check.id, review, note),
  );
