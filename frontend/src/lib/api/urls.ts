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
  ORGANISATION: {
    REGISTER: '/organisations/register',
    /** The organisation of the signed-in user. */
    CURRENT: '/organisation',
  },
  ANALYTICS: {
    DASHBOARD: '/analytics/dashboard',
  },
  JOBS: {
    LIST: '/jobs',
  },
  CANDIDATES: {
    /** Everyone in the organisation, from campaigns and added directly. */
    LIST: '/candidates',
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
  CAMPAIGNS: {
    LIST: '/campaigns',
    TEMPLATES: '/campaigns/templates',
    ONE: (id: string) => `/campaigns/${encodeURIComponent(id)}`,
    /** Parts of one campaign, such as `skills`, `publish` or `applications`. */
    PART: (id: string, part: string) => `/campaigns/${encodeURIComponent(id)}/${part}`,
    TEST_QUESTION: (id: string) => `/test-questions/${encodeURIComponent(id)}`,
    INTERVIEW_QUESTION: (id: string) => `/interview-questions/${encodeURIComponent(id)}`,
    SAVED_QUESTIONS: '/saved-questions',
    SAVED_QUESTION: (id: string) => `/saved-questions/${encodeURIComponent(id)}`,
    BACKGROUND_JOB: (id: string) => `/background-jobs/${encodeURIComponent(id)}`,
  },
  APPLICATIONS: {
    ONE: (id: string) => `/applications/${encodeURIComponent(id)}`,
    /** Parts of one application, such as `decisions` or `personal-link`. */
    PART: (id: string, part: string) => `/applications/${encodeURIComponent(id)}/${part}`,
  },
  /** The team's work on applications. */
  REVIEW: {
    NOTE: (id: string) => `/notes/${encodeURIComponent(id)}`,
    WARNING: (id: string) => `/warnings/${encodeURIComponent(id)}/review`,
    MARK: (id: string) => `/marks/${encodeURIComponent(id)}`,
    CONTINUE_ATTEMPT: (id: string) => `/attempts/${encodeURIComponent(id)}/continue`,
    END_ATTEMPT: (id: string) => `/attempts/${encodeURIComponent(id)}/end`,
    HELP_REPLY: (id: string) => `/help-requests/${encodeURIComponent(id)}/reply`,
    MESSAGES: '/messages',
    RESEND: (id: string) => `/messages/${encodeURIComponent(id)}/resend`,
    DELETION_REQUESTS: '/deletion-requests',
    COMPLETE_DELETION: (id: string) => `/deletion-requests/${encodeURIComponent(id)}/complete`,
    HOME_ACTIONS: '/home/actions',
  },
  /** No login. */
  PUBLIC: {
    CAMPAIGN: (slug: string) => `/public/campaigns/${encodeURIComponent(slug)}`,
    APPLY: (slug: string) => `/public/campaigns/${encodeURIComponent(slug)}/applications`,
    LINKS: '/public/links',
  },
  /** The candidate's own cookie, not the team's. */
  CANDIDATE: {
    SESSION: '/candidate/session',
    LOGOUT: '/candidate/logout',
    ME: '/candidate/me',
    DATA_NOTICE: '/candidate/data-notice',
    DELETION_REQUEST: '/candidate/deletion-request',
    ASK_NEW_TIME: '/candidate/interview-window/request',
    HELP_REQUESTS: '/candidate/help-requests',
    /** Parts of one step: `notice` or `attempts`. */
    STEP: (id: string, part: string) => `/candidate/steps/${encodeURIComponent(id)}/${part}`,
    ATTEMPT: (id: string) => `/candidate/attempts/${encodeURIComponent(id)}`,
    /** Parts of one attempt, such as `submit` or `warnings`. */
    ATTEMPT_PART: (id: string, part: string) => `/candidate/attempts/${encodeURIComponent(id)}/${part}`,
    ANSWER: (id: string, questionId: string) =>
      `/candidate/attempts/${encodeURIComponent(id)}/answers/${encodeURIComponent(questionId)}`,
    TURN_ANSWER: (id: string, turnId: string) =>
      `/candidate/attempts/${encodeURIComponent(id)}/turns/${encodeURIComponent(turnId)}/answer`,
  },
} as const;
