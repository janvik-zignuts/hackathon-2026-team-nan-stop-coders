import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { Interviewer, InterviewerDetails } from '../types';

// One function for each endpoint.
export const interviewersService = {
  list: (options?: { signal?: AbortSignal }) => api.get<{ items: Interviewer[] }>(urls.PLATFORM.INTERVIEWERS, options),
  create: (body: InterviewerDetails) => api.post<Interviewer>(urls.PLATFORM.INTERVIEWERS, body),
  /** Changes the draft. The published values stay in use. */
  update: (id: string, body: Partial<InterviewerDetails>) =>
    api.patch<Interviewer>(urls.PLATFORM.INTERVIEWER(id), body),
  publish: (id: string) => api.post<Interviewer>(urls.PLATFORM.PUBLISH_INTERVIEWER(id)),
  remove: (id: string) => api.delete<void>(urls.PLATFORM.INTERVIEWER(id)),
};
