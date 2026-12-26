import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type {
  BrowserEvent,
  ConsentInput,
  InterviewInfo,
  InvitationKey,
  JoinDetails,
  ScanCheck,
  SessionState,
} from '../types';

type Options = { signal?: AbortSignal };

// One function for each endpoint.
export const interviewService = {
  /** Sets the candidate cookie, so the link and the code are not needed after it. */
  open: (key: InvitationKey, options?: Options) => api.post<Record<string, never>>(urls.INTERVIEW.OPEN, key, options),
  getInfo: (options?: Options) => api.get<InterviewInfo>(urls.INTERVIEW.INFO, options),
  acceptConsent: (input: ConsentInput) => api.post<Record<string, never>>(urls.INTERVIEW.CONSENT, input),
  join: () => api.post<JoinDetails>(urls.INTERVIEW.SESSION),
  /** Where the look around the room is. The server also uses it to send the interviewer. */
  checkScan: (options?: Options) => api.post<ScanCheck>(urls.INTERVIEW.SCAN_CHECK, undefined, options),
  getSession: (options?: Options) => api.get<SessionState>(urls.INTERVIEW.SESSION, options),
  saveEvents: (events: BrowserEvent[]) => api.post<Record<string, never>>(urls.INTERVIEW.EVENTS, { events }),
  end: () => api.post<Record<string, never>>(urls.INTERVIEW.END),
};
