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
  /** Shown to users as "Openings". The backend calls them jobs. */
  JOBS: {
    LIST: '/jobs',
    CREATE: '/jobs',
    DETAIL: (id: string) => `/jobs/${encodeURIComponent(id)}`,
    UPDATE: (id: string) => `/jobs/${encodeURIComponent(id)}`,
  },
  /** Shown to users as "Candidates". Covers both direct ("NORMAL") and campaign candidates. */
  CANDIDATES: {
    LIST: '/candidates',
    CREATE: '/candidates',
    DETAIL: (id: string) => `/candidates/${encodeURIComponent(id)}`,
    UPDATE: (id: string) => `/candidates/${encodeURIComponent(id)}`,
    /** Several people for one job. */
    BULK: '/candidates/bulk',
    IMPORT_CHECK: '/candidates/imports/check',
    IMPORT_CONFIRM: '/candidates/imports/confirm',
  },
  RESUME_READINGS: {
    /** Upload one resume; the backend reads it and fills the candidate form. */
    CREATE: '/resume-readings',
    /** Several at once: repeat `ids`. */
    LIST: '/resume-readings',
    DETAIL: (id: string) => `/resume-readings/${encodeURIComponent(id)}`,
    PREVIEW: (id: string) => `/resume-readings/${encodeURIComponent(id)}/preview`,
  },
  /** The resume evidence already on a saved candidate ("application"), not the upload-time reading. */
  APPLICATIONS: {
    RESUME: (id: string) => `/applications/${encodeURIComponent(id)}/resume`,
    RESUME_LINK: (id: string) => `/applications/${encodeURIComponent(id)}/resume/link`,
    /** Compares the resume with the job again. */
    RESUME_MATCH: (id: string) => `/applications/${encodeURIComponent(id)}/resume/match`,
  },
  BACKGROUND_JOBS: {
    DETAIL: (id: string) => `/background-jobs/${encodeURIComponent(id)}`,
  },
  INVITES: {
    /** A candidate's interview link. */
    BY_TOKEN: (token: string) => `/invites/${encodeURIComponent(token)}`,
    /** A team member's link to join an organisation. */
    PREVIEW: '/invites/preview',
    ACCEPT: '/invites/accept',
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
