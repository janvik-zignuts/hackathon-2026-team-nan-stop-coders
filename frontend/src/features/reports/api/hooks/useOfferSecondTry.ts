import type { WindowInput } from '../../types';
import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useOfferSecondTry = (applicationId: string) =>
  useReportMutation(applicationId, (body: { step_id: string; window?: WindowInput }) =>
    reportsService.offerSecondTry(applicationId, body),
  );
