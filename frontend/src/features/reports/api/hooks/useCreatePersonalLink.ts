import { useMutation } from '@tanstack/react-query';

import { reportsService } from '../reportsService';

/** Changes nothing else on the report. The link is shown only once, so it is not cached. */
export const useCreatePersonalLink = () => useMutation({ mutationFn: reportsService.createPersonalLink, gcTime: 0 });
