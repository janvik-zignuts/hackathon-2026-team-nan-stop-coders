import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';
import type { Session } from '@/lib/auth/types';

import type { ForgotPasswordInput, LoginInput, ProfileInput, RegisterInput } from '../schema';
import type { InvitePreview, LoginPortal, OrganisationRegistered } from '../types';

type RequestOptions = { signal?: AbortSignal };
type AcceptInviteBody = { token: string; name?: string; password: string };

// One function for each endpoint. Reading the session is in `lib/auth`, because every feature needs it.
export const authService = {
  login: (body: LoginInput & { portal: LoginPortal }) => api.post<Session>(urls.AUTH.LOGIN, body),
  logout: () => api.post<void>(urls.AUTH.LOGOUT),
  /** Every device, this one included. */
  logoutAll: () => api.post<void>(urls.AUTH.LOGOUT_ALL),
  /** Keeps this login and ends the others. */
  changePassword: (body: { current_password: string; new_password: string }) =>
    api.post<void>(urls.AUTH.CHANGE_PASSWORD, body),
  updateProfile: (body: ProfileInput) => api.patch<Session>(urls.AUTH.ME, body),
  /** Succeeds whether or not the email has an account. */
  forgotPassword: (body: ForgotPasswordInput) => api.post<void>(urls.AUTH.FORGOT_PASSWORD, body),
  /** Logs out every device, including this browser. It does not log the person in. */
  resetPassword: (body: { token: string; new_password: string }) => api.post<void>(urls.AUTH.RESET_PASSWORD, body),
  /** The organisation is active as soon as its admin sets a password with the emailed link. */
  registerOrganisation: (body: RegisterInput) => api.post<OrganisationRegistered>(urls.ORGANISATION.REGISTER, body),
  previewInvite: (token: string, options?: RequestOptions) =>
    api.post<InvitePreview>(urls.INVITES.PREVIEW, { token }, options),
  /** Uses up the invite. It does not log the person in. */
  // Given more time than usual: a sleeping server is slow, and giving up does not stop it using the invite.
  acceptInvite: (body: AcceptInviteBody) => api.post<void>(urls.INVITES.ACCEPT, body, { timeoutMs: 60_000 }),
  renameOrganisation: (name: string) => api.patch<void>(urls.ORGANISATION.CURRENT, { name }),
};
