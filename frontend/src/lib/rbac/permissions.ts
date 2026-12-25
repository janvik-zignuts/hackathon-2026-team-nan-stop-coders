/**
 * Every module and the actions it supports. This is the only place a permission is declared:
 * the `Permission` type is built from it, so a misspelled permission does not compile.
 * Names follow the backend's `module.action` format (`MODULES` in backend/scripts/seed.py).
 * The super admin has no permissions: the platform pages check the account type instead.
 */
export const MODULES = {
  dashboard: ['read'],
  /** Shown to users as "Positions". */
  campaigns: ['read', 'create', 'update', 'delete'],
  candidates: ['read', 'create', 'update', 'delete', 'invite', 'review'],
  templates: ['read', 'create', 'update', 'delete', 'approve'],
  interviews: ['read'],
  practicals: ['read'],
  group_discussions: ['read', 'create', 'manage'],
  reports: ['read', 'create', 'decide'],
  team: ['read', 'invite', 'update', 'manage_roles'],
  settings: ['read', 'update'],
} as const satisfies Record<string, readonly string[]>;

export type Module = keyof typeof MODULES;

export type Permission = { [M in Module]: `${M}.${(typeof MODULES)[M][number]}` }[Module];
