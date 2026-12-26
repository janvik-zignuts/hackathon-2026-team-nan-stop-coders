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
  APPLICATIONS: {
    ONE: (id: string) => `/applications/${encodeURIComponent(id)}`,
    /** Parts of one application, such as `decisions` or `personal-link`. */
    PART: (id: string, part: string) => `/applications/${encodeURIComponent(id)}/${part}`,
    /** The resume evidence already on a saved candidate ("application"), not the upload-time reading. */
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
    SCAN_CHECK: '/candidate/voice-interview/scan/check',
    EVENTS: '/candidate/voice-interview/events',
    END: '/candidate/voice-interview/end',
  },
  /** The hiring team's side of voice interviews. */
  VOICE_INTERVIEWS: {
    PROCTORING_OPTIONS: '/proctoring/options',
    INVITATION: (applicationId: string) => `/applications/${encodeURIComponent(applicationId)}/voice-invitation`,
    INVITATION_LINK: (applicationId: string) =>
      `/applications/${encodeURIComponent(applicationId)}/voice-invitation/link`,
    REVOKE_INVITATION: (applicationId: string) =>
      `/applications/${encodeURIComponent(applicationId)}/voice-invitation/revoke`,
    LIST: (applicationId: string) => `/applications/${encodeURIComponent(applicationId)}/voice-interviews`,
    TRANSCRIPT: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/transcript`,
    EVENTS: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/events`,
    REVIEW_EVENT: (id: string, eventId: string) =>
      `/voice-interviews/${encodeURIComponent(id)}/events/${encodeURIComponent(eventId)}/review`,
    EVALUATION: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/evaluation`,
    /** The score of its group discussion. */
    DISCUSSION: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/discussion-evaluation`,
    RECORDINGS: (applicationId: string) => `/applications/${encodeURIComponent(applicationId)}/recordings`,
    RECORDING_LINK: (applicationId: string, id: string) =>
      `/applications/${encodeURIComponent(applicationId)}/recordings/${encodeURIComponent(id)}/link`,
  },
  ORGANISATION: {
    REGISTER: '/organisations/register',
    /** The organisation of the signed-in user. */
    CURRENT: '/organisation',
  },
  /** The organisation's own credits, orders and invoices. Owner only. */
  BILLING: {
    OVERVIEW: '/billing',
    DETAILS: '/billing/details',
    ORDERS: '/billing/orders',
    CANCEL_ORDER: (id: string) => `/billing/orders/${encodeURIComponent(id)}/cancel`,
    REPORT_PAYMENT: (id: string) => `/billing/orders/${encodeURIComponent(id)}/report-payment`,
    ONLINE_PAYMENT: (id: string) => `/billing/orders/${encodeURIComponent(id)}/online-payment`,
    CONFIRM_ONLINE_PAYMENT: (id: string) => `/billing/orders/${encodeURIComponent(id)}/online-payment/confirm`,
    SWITCH_TO_FREE: '/billing/switch-to-free',
    CREDIT_TRANSACTIONS: '/billing/credit-transactions',
    INVOICES: '/billing/invoices',
    INVOICE: (id: string) => `/billing/invoices/${encodeURIComponent(id)}`,
    /** The plans anyone can buy. Public. */
    PLANS: '/plans',
  },
  ANALYTICS: {
    DASHBOARD: '/analytics/dashboard',
    CAMPAIGN: (id: string) => `/analytics/campaigns/${encodeURIComponent(id)}`,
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
    MEMBER_ROLES: (id: string) => `/team/members/${encodeURIComponent(id)}/roles`,
    MEMBER_MODULES: (id: string) => `/team/members/${encodeURIComponent(id)}/modules`,
    INVITES: '/team/invites',
    INVITE: (id: string) => `/team/invites/${encodeURIComponent(id)}`,
    RENEW_INVITE: (id: string) => `/team/invites/${encodeURIComponent(id)}/renew`,
    ROLES: '/team/roles',
    ROLE: (id: string) => `/team/roles/${encodeURIComponent(id)}`,
    ROLE_PERMISSIONS: (id: string) => `/team/roles/${encodeURIComponent(id)}/permissions`,
    ACCESS_OPTIONS: '/team/access-options',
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
    WORK_FILE: (id: string, fileId: string) =>
      `/candidate/attempts/${encodeURIComponent(id)}/work-files/${encodeURIComponent(fileId)}`,
    ATTACHMENT_LINK: (id: string, fileId: string) =>
      `/candidate/attempts/${encodeURIComponent(id)}/attachments/${encodeURIComponent(fileId)}/link`,
    PROJECT_RUN: (id: string, runId: string) =>
      `/candidate/attempts/${encodeURIComponent(id)}/project/runs/${encodeURIComponent(runId)}`,
    TURN_ANSWER: (id: string, turnId: string) =>
      `/candidate/attempts/${encodeURIComponent(id)}/turns/${encodeURIComponent(turnId)}/answer`,
  },
} as const;
