import { useMutation } from '@tanstack/react-query';

import type { DecisionEmail, TimeWindow } from '../../types';
import { reportsService } from '../reportsService';

export const usePreviewEmail = (id: string) =>
  useMutation({
    mutationFn: ({ template, window }: { template: DecisionEmail; window?: TimeWindow }) =>
      reportsService.previewEmail(id, template, window),
  });
