/**
 * The first part of every platform query key. A feature that changes another feature's data invalidates it
 * by this root, because features do not import each other.
 */
export const PLATFORM_KEYS = {
  organisations: ['organisations'],
  overview: ['platform-overview'],
  users: ['platform-users'],
  audit: ['platform-audit'],
  plans: ['platform-plans'],
  billing: ['platform-billing'],
  interviewers: ['platform-interviewers'],
  topics: ['platform-topics'],
  /** The owner's own billing, not the super admin's. */
  ownBilling: ['own-billing'],
} as const;
