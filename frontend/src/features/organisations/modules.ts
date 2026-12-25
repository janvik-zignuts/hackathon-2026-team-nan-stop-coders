import type { Module } from '@/lib/rbac/permissions';

/**
 * The modules a super admin can switch on for a company. The backend has no endpoint that lists them
 * before a company exists. The core modules (dashboard, team, settings) are always on, so they are not sent.
 */
export const OPTIONAL_MODULES = [
  { code: 'campaigns', name: 'Jobs' },
  { code: 'candidates', name: 'Candidates' },
  { code: 'templates', name: 'Templates' },
  { code: 'interviews', name: 'Interviews' },
  { code: 'practicals', name: 'Practicals' },
  { code: 'group_discussions', name: 'Group discussions' },
  { code: 'reports', name: 'Reports' },
] as const satisfies readonly { code: Module; name: string }[];

export const ALL_MODULE_CODES: string[] = OPTIONAL_MODULES.map(({ code }) => code);
