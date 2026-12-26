import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { ApplyResult, CandidatePage, HelpType, PublicCampaign } from '../types';

type Options = { signal?: AbortSignal };

const { PUBLIC, CANDIDATE } = urls;

export const candidatePortalService = {
  campaign: (slug: string, options?: Options) => api.get<PublicCampaign>(PUBLIC.CAMPAIGN(slug), options),
  apply: (slug: string, form: FormData) => api.post<ApplyResult>(PUBLIC.APPLY(slug), form),
  /** Always answers the same, so nobody can find out who applied. */
  sendLink: (slug: string, email: string) => api.post<unknown>(PUBLIC.LINKS, { slug, email }),

  signIn: (token: string) => api.post<unknown>(CANDIDATE.SESSION, { token }),
  signOut: () => api.post<unknown>(CANDIDATE.LOGOUT),
  me: (options?: Options) => api.get<CandidatePage>(CANDIDATE.ME, options),
  acceptDataNotice: () => api.post<unknown>(CANDIDATE.DATA_NOTICE),
  /** Sets the cookie of the interview page for the open round. It starts nothing and uses no credit. */
  openCall: () => api.post<unknown>(urls.INTERVIEW.OPEN_OWN),
  requestDeletion: () => api.post<unknown>(CANDIDATE.DELETION_REQUEST),
  askForHelp: (type: HelpType, note: string) => api.post<unknown>(CANDIDATE.HELP_REQUESTS, { type, note }),
  askNewTime: (text: string) => api.post<unknown>(CANDIDATE.ASK_NEW_TIME, { text }),
};
