/**
 * Every module and the actions it supports. This is the only place a permission is declared:
 * the `Permission` type is built from it, so a misspelled permission does not compile.
 * Names follow the backend's `module:action` format.
 */
export const MODULES = {
  // Platform modules, used by the super admin.
  organisations: ['read', 'update'],
  platform_users: ['read', 'update'],
  plans: ['read', 'create', 'update'],
  payments: ['read', 'create'],
  interviewers: ['read', 'update'],
  discussion_topics: ['read', 'create', 'update', 'delete'],

  // Organisation modules.
  dashboard: ['read'],
  jobs: ['read', 'create', 'update', 'delete'],
  candidates: ['read', 'create', 'update', 'delete'],
  templates: ['read', 'create', 'update', 'delete'],
  reports: ['read', 'decide'],
  users: ['read', 'create', 'update', 'delete'],
  settings: ['read', 'update'],
} as const satisfies Record<string, readonly string[]>;

export type Module = keyof typeof MODULES;

export type Permission = { [M in Module]: `${M}:${(typeof MODULES)[M][number]}` }[Module];
