import { queryOptions, useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

const proctoringOptions = queryOptions({
  queryKey: ['proctoringOptions'],
  queryFn: ({ signal }) => api.get<{ can_proctor: boolean }>(urls.VOICE_INTERVIEWS.PROCTORING_OPTIONS, { signal }),
});

/** `can_proctor` is false when this server is not set up for camera checks. */
export const useProctoringOptions = () => useQuery(proctoringOptions);
