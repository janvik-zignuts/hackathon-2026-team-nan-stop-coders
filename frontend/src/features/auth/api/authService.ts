import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';
import type { Session } from '@/lib/auth/types';

import type { LoginInput, RegisterInput } from '../schema';
import type { InvitePreview } from '../types';

type RequestOptions = { signal?: AbortSignal };
type AcceptInviteBody = { token: string; name?: string; password: string };

// One function for each endpoint. Reading the session is in `lib/auth`, because every feature needs it.
export const authService = {
  login: (body: LoginInput) => api.post<Session>(urls.AUTH.LOGIN, body),
  logout: () => api.post<void>(urls.AUTH.LOGOUT),
  /** Sends a request to join. The person can log in once a super admin approves it. */
  registerOrganisation: (body: RegisterInput) => api.post<void>(urls.ORGANISATION.REGISTER, body),
  previewInvite: (token: string, options?: RequestOptions) =>
    api.post<InvitePreview>(urls.INVITES.PREVIEW, { token }, options),
  /** Uses up the invite. It does not log the person in. */
  acceptInvite: (body: AcceptInviteBody) => api.post<void>(urls.INVITES.ACCEPT, body),
  renameOrganisation: (name: string) => api.patch<void>(urls.ORGANISATION.CURRENT, { name }),
};
