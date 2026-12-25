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
    OVERVIEW: '/platform/overview',
    AUDIT_EVENTS: '/platform/audit-events',
    ORGANISATIONS: '/platform/organisations',
    INVITE_ORGANISATION: '/platform/organisations/invite',
    ORGANISATION: (id: string) => `/platform/organisations/${encodeURIComponent(id)}`,
    ACTIVATE_ORGANISATION: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/activate`,
    DEACTIVATE_ORGANISATION: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/deactivate`,
    RENEW_OWNER_INVITE: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/renew-invite`,
    TRANSFER_OWNERSHIP: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/transfer-ownership`,
    ORGANISATION_MODULES: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/modules`,
    ORGANISATION_PLAN: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/plan`,
    ORGANISATION_CREDITS: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/credits`,
    CREDIT_TRANSACTIONS: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/credit-transactions`,
    CREDIT_ADJUSTMENTS: (id: string) => `/platform/organisations/${encodeURIComponent(id)}/credit-adjustments`,
    USERS: '/platform/users',
    USER: (id: string) => `/platform/users/${encodeURIComponent(id)}`,
    ACTIVATE_USER: (id: string) => `/platform/users/${encodeURIComponent(id)}/activate`,
    DEACTIVATE_USER: (id: string) => `/platform/users/${encodeURIComponent(id)}/deactivate`,
    SEND_PASSWORD_RESET: (id: string) => `/platform/users/${encodeURIComponent(id)}/send-password-reset`,
    PLANS: '/platform/plans',
    PLAN: (id: string) => `/platform/plans/${encodeURIComponent(id)}`,
    ORDERS: '/platform/orders',
    ORDER: (id: string) => `/platform/orders/${encodeURIComponent(id)}`,
    CANCEL_ORDER: (id: string) => `/platform/orders/${encodeURIComponent(id)}/cancel`,
    ORDER_PAYMENT: (id: string) => `/platform/orders/${encodeURIComponent(id)}/payment`,
    PAYMENTS: '/platform/payments',
    REFUND_PAYMENT: (id: string) => `/platform/payments/${encodeURIComponent(id)}/refund`,
    INVOICES: '/platform/invoices',
    INVOICE: (id: string) => `/platform/invoices/${encodeURIComponent(id)}`,
    INTERVIEWERS: '/platform/ai-interviewers',
    INTERVIEWER: (id: string) => `/platform/ai-interviewers/${encodeURIComponent(id)}`,
    PUBLISH_INTERVIEWER: (id: string) => `/platform/ai-interviewers/${encodeURIComponent(id)}/publish`,
    TOPICS: '/platform/discussion-topics',
    TOPIC: (id: string) => `/platform/discussion-topics/${encodeURIComponent(id)}`,
  },
  TEAM: {
    MEMBERS: '/team/members',
    MEMBER: (id: string) => `/team/members/${encodeURIComponent(id)}`,
    INVITES: '/team/invites',
    ROLES: '/team/roles',
  },
} as const;
