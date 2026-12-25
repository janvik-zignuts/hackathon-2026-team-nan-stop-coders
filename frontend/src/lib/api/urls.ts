// Endpoint paths, grouped by feature. Paths are relative to `/api/v1` (see `client.ts`).
// Add a group only when a service in `features/*/api/*Service.ts` needs it.
export const urls = {
  AUTH: {
    CHANGE_PASSWORD: '/auth/change-password',
    FORGOT_PASSWORD: '/auth/forgot-password',
    LOGIN: '/auth/login',
    LOGOUT: '/auth/logout',
    LOGOUT_ALL: '/auth/logout-all',
    ME: '/auth/me',
    REFRESH: '/auth/refresh',
    RESET_PASSWORD: '/auth/reset-password',
  },
  INVITES: {
    /** A candidate's interview link. */
    BY_TOKEN: (token: string) => `/invites/${encodeURIComponent(token)}`,
    /** A team member's link to join an organisation. */
    PREVIEW: '/invites/preview',
    ACCEPT: '/invites/accept',
  },
  /** The candidate's voice interview. A cookie identifies the candidate; there is no login. */
  INTERVIEW: {
    OPEN: '/public/interview-invitations/open',
    INFO: '/candidate/voice-interview',
    CONSENT: '/candidate/voice-interview/consent',
    SESSION: '/candidate/voice-interview/session',
    EVENTS: '/candidate/voice-interview/events',
    END: '/candidate/voice-interview/end',
  },
  ORGANISATION: {
    REGISTER: '/organisations/register',
    /** The organisation of the signed-in user. */
    CURRENT: '/organisation',
  },
  /** Super admin only. */
  PLATFORM: {
    ORGANISATIONS: '/platform/organisations',
    INVITE_ORGANISATION: '/platform/organisations/invite',
    ORGANISATION: (id: string) => `/platform/organisations/${encodeURIComponent(id)}`,
    RENEW_OWNER_INVITE: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/renew-invite`,
  },
  TEAM: {
    MEMBERS: '/team/members',
    MEMBER: (id: string) => `/team/members/${encodeURIComponent(id)}`,
    INVITES: '/team/invites',
    ROLES: '/team/roles',
  },
} as const;
