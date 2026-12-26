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
    /** The opening's own skills, rounds and questions, kept in a campaign that no list shows. */
    SETUP: (id: string) => `/jobs/${encodeURIComponent(id)}/setup`,
  },
  FILES: {
    UPLOAD: '/files',
  },
  /** The topics that an organisation can use: its own and those of Verviq. */
  DISCUSSION_TOPICS: {
    LIST: '/discussion-topics',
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
    DETAIL: (id: string) => `/applications/${encodeURIComponent(id)}`,
    ACCEPT_ANYWAY: (id: string) => `/applications/${encodeURIComponent(id)}/accept-anyway`,
    ANSWERS: (id: string) => `/applications/${encodeURIComponent(id)}/answers`,
    WARNINGS: (id: string) => `/applications/${encodeURIComponent(id)}/warnings`,
    RATINGS: (id: string) => `/applications/${encodeURIComponent(id)}/ratings`,
    NOTES: (id: string) => `/applications/${encodeURIComponent(id)}/notes`,
    DECISIONS: (id: string) => `/applications/${encodeURIComponent(id)}/decisions`,
    HISTORY: (id: string) => `/applications/${encodeURIComponent(id)}/history`,
    LEAVE_OUT: (id: string) => `/applications/${encodeURIComponent(id)}/leave-out`,
    LEFT_OUT_STEP: (id: string, stepId: string) =>
      `/applications/${encodeURIComponent(id)}/leave-out/${encodeURIComponent(stepId)}`,
    SECOND_TRY: (id: string) => `/applications/${encodeURIComponent(id)}/second-try`,
    INTERVIEW_WINDOW: (id: string) => `/applications/${encodeURIComponent(id)}/interview-window`,
    RECOMMENDATION: (id: string) => `/applications/${encodeURIComponent(id)}/recommendation`,
    REVIEWED: (id: string) => `/applications/${encodeURIComponent(id)}/reviewed`,
    RESUME_QUESTIONS: (id: string) => `/applications/${encodeURIComponent(id)}/resume-questions`,
    SUGGEST_RESUME_QUESTIONS: (id: string) => `/applications/${encodeURIComponent(id)}/resume-questions/suggestions`,
    RESUME_QUESTION: (id: string, questionId: string) =>
      `/applications/${encodeURIComponent(id)}/resume-questions/${encodeURIComponent(questionId)}`,
    PERSONAL_LINK: (id: string) => `/applications/${encodeURIComponent(id)}/personal-link`,
    MESSAGE_PREVIEW: (id: string) => `/applications/${encodeURIComponent(id)}/message-preview`,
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
    /** From the candidate's own page, without a link or a code. */
    OPEN_OWN: '/candidate/voice-interview/open',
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
    /** The camera checks in short. */
    INTEGRITY: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/integrity`,
    INTEGRITY_TIMELINE: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/integrity/timeline`,
    REVIEW_INTEGRITY: (id: string, eventId: string) =>
      `/voice-interviews/${encodeURIComponent(id)}/integrity/${encodeURIComponent(eventId)}/review`,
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
    ONE: (id: string) => `/campaigns/${encodeURIComponent(id)}`,
    /** Parts of one campaign, such as `skills`, `publish` or `applications`. */
    PART: (id: string, part: string) => `/campaigns/${encodeURIComponent(id)}/${part}`,
    TEST_QUESTION: (id: string) => `/test-questions/${encodeURIComponent(id)}`,
    INTERVIEW_QUESTION: (id: string) => `/interview-questions/${encodeURIComponent(id)}`,
    SAVED_QUESTIONS: '/saved-questions',
    SAVED_QUESTION: (id: string) => `/saved-questions/${encodeURIComponent(id)}`,
    BACKGROUND_JOB: (id: string) => `/background-jobs/${encodeURIComponent(id)}`,
    CREATE: '/campaigns',
    DETAIL: (id: string) => `/campaigns/${encodeURIComponent(id)}`,
    SUGGESTIONS: (id: string) => `/campaigns/${encodeURIComponent(id)}/suggestions`,
    SKILLS: (id: string) => `/campaigns/${encodeURIComponent(id)}/skills`,
    RULES: (id: string) => `/campaigns/${encodeURIComponent(id)}/rules`,
    STEPS: (id: string) => `/campaigns/${encodeURIComponent(id)}/steps`,
    APPROVAL: (id: string, part: 'skills' | 'steps' | 'rules') =>
      `/campaigns/${encodeURIComponent(id)}/approvals/${encodeURIComponent(part)}`,
    ROUNDS: (id: string) => `/campaigns/${encodeURIComponent(id)}/rounds`,
    SUGGEST_ROUNDS: (id: string) => `/campaigns/${encodeURIComponent(id)}/rounds/suggestions`,
    SUGGEST_CONTENT: (id: string) => `/campaigns/${encodeURIComponent(id)}/rounds/content/suggestions`,
    FINALISATION: (id: string) => `/campaigns/${encodeURIComponent(id)}/finalisation`,
    /** Adds an opening that is ready, with a copy of its skills, rounds and questions. */
    ADD_FROM_OPENING: (id: string) => `/campaigns/${encodeURIComponent(id)}/jobs/from-opening`,
    /** Replaces that copy with what the opening has now. */
    SYNC_JOB: (id: string, jobId: string) =>
      `/campaigns/${encodeURIComponent(id)}/jobs/${encodeURIComponent(jobId)}/sync`,
    COMPARE: (id: string, jobId: string) =>
      `/campaigns/${encodeURIComponent(id)}/jobs/${encodeURIComponent(jobId)}/compare`,
    MONITORING: (id: string) => `/campaigns/${encodeURIComponent(id)}/monitoring`,
    NOTICE: (id: string) => `/campaigns/${encodeURIComponent(id)}/notice`,
    REVIEWER_OPTIONS: (id: string) => `/campaigns/${encodeURIComponent(id)}/reviewer-options`,
    REVIEWERS: (id: string) => `/campaigns/${encodeURIComponent(id)}/reviewers`,
    MISSING: (id: string) => `/campaigns/${encodeURIComponent(id)}/missing`,
    PUBLISH: (id: string) => `/campaigns/${encodeURIComponent(id)}/publish`,
    STATUS: (id: string) => `/campaigns/${encodeURIComponent(id)}/status`,
    COPY: (id: string) => `/campaigns/${encodeURIComponent(id)}/copy`,
    QR: (id: string) => `/campaigns/${encodeURIComponent(id)}/qr`,
    PROGRESS: (id: string) => `/campaigns/${encodeURIComponent(id)}/progress`,
    QUESTIONS: (id: string) => `/campaigns/${encodeURIComponent(id)}/questions`,
    TEST_QUESTIONS: (id: string) => `/campaigns/${encodeURIComponent(id)}/test-questions`,
    APPROVE_ALL_QUESTIONS: (id: string) => `/campaigns/${encodeURIComponent(id)}/test-questions/approve-all`,
    TEST_QUESTION_ORDER: (id: string) => `/campaigns/${encodeURIComponent(id)}/test-questions/order`,
    QUESTIONS_FROM_SAVED: (id: string) => `/campaigns/${encodeURIComponent(id)}/test-questions/from-saved`,
    INTERVIEW_QUESTIONS: (id: string) => `/campaigns/${encodeURIComponent(id)}/interview-questions`,
    UPLOADS: (id: string) => `/campaigns/${encodeURIComponent(id)}/uploads`,
    CONFIRM_UPLOADS: (id: string) => `/campaigns/${encodeURIComponent(id)}/uploads/confirm`,
    RESUMES: (id: string) => `/campaigns/${encodeURIComponent(id)}/resumes`,
    APPLICATIONS: (id: string) => `/campaigns/${encodeURIComponent(id)}/applications`,
    BULK_DECISION: (id: string) => `/campaigns/${encodeURIComponent(id)}/applications/bulk`,
    BOARD: (id: string) => `/campaigns/${encodeURIComponent(id)}/board`,
    EXPORT: (id: string) => `/campaigns/${encodeURIComponent(id)}/export`,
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
  ROUNDS: {
    APPROVAL: (stepId: string) => `/rounds/${encodeURIComponent(stepId)}/approval`,
    /** The task of a round without questions. */
    CONTENT: (stepId: string) => `/rounds/${encodeURIComponent(stepId)}/content`,
    PROJECT_KITS: '/project-kits',
    CHECK_PROJECT: (stepId: string) => `/rounds/${encodeURIComponent(stepId)}/project/check`,
    INTERVIEW_SETUP: (stepId: string) => `/rounds/${encodeURIComponent(stepId)}/interview-setup`,
    SUGGESTIONS: (stepId: string) => `/rounds/${encodeURIComponent(stepId)}/suggestions`,
    ANOTHER_QUESTION: (stepId: string, questionId: string) =>
      `/rounds/${encodeURIComponent(stepId)}/questions/${encodeURIComponent(questionId)}/suggestions`,
  },
  QUESTIONS: {
    TEST: (id: string) => `/test-questions/${encodeURIComponent(id)}`,
    APPROVE_TEST: (id: string) => `/test-questions/${encodeURIComponent(id)}/approve`,
    SAVED: '/saved-questions',
    SAVED_ITEM: (id: string) => `/saved-questions/${encodeURIComponent(id)}`,
  },
  MESSAGES: {
    LIST: '/messages',
    RESEND: (id: string) => `/messages/${encodeURIComponent(id)}/resend`,
  },
  REVIEWS: {
    NOTE: (id: string) => `/notes/${encodeURIComponent(id)}`,
    WARNING_REVIEW: (id: string) => `/warnings/${encodeURIComponent(id)}/review`,
    MARK: (id: string) => `/marks/${encodeURIComponent(id)}`,
    CONTINUE_ATTEMPT: (id: string) => `/attempts/${encodeURIComponent(id)}/continue`,
    END_ATTEMPT: (id: string) => `/attempts/${encodeURIComponent(id)}/end`,
    REPLY_HELP: (id: string) => `/help-requests/${encodeURIComponent(id)}/reply`,
  },
} as const;
