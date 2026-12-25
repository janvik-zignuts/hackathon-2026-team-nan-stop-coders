import type { WindowInput } from '../../types';
import { reportsService } from '../reportsService';
import { useReportMutation } from '../useReportMutation';

export const useOfferTime = (applicationId: string) =>
  useReportMutation(applicationId, (body: WindowInput & { notify: boolean; message?: string }) =>
    reportsService.offerTime(applicationId, body),
  );
