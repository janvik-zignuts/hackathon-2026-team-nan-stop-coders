// Pure rules about permissions, shared by the team screens.
import type { ModuleOption, Role } from './types';

const moduleOf = (permission: string) => permission.split('.')[0];

/** The modules in which any of these roles allows something. */
export function getRoleModules(roles: readonly Role[], modules: readonly ModuleOption[]): ModuleOption[] {
  const allowed = new Set(roles.flatMap((role) => role.permissions.map(moduleOf)));
  return modules.filter((module) => allowed.has(module.code));
}

/** False for a role with access that you do not have: the API refuses to give it. */
export function canGiveRole(role: Role, modules: readonly ModuleOption[]): boolean {
  const refused = new Set(
    modules.flatMap((module) => module.permissions.filter((option) => !option.can_give).map(({ code }) => code)),
  );
  return !role.permissions.some((permission) => refused.has(permission));
}

export const ACCESS_LEVELS = ['read', 'write', 'delete'] as const;
export type AccessLevel = (typeof ACCESS_LEVELS)[number];

export const LEVEL_LABELS: Record<AccessLevel, string> = { read: 'Read', write: 'Write', delete: 'Delete' };

const actionOf = (code: string) => code.slice(code.indexOf('.') + 1);

/** The permissions behind one column of the table. "Write" is every action that is not reading or deleting. */
export function getLevelOptions(module: ModuleOption, level: AccessLevel) {
  return module.permissions.filter(({ code }) => {
    const action = actionOf(code);
    return level === 'write' ? action !== 'read' && action !== 'delete' : action === level;
  });
}

/** "create, update, invite": what ticking Write gives in this module. Empty when it has no Write. */
export function getWriteSummary(module: ModuleOption): string {
  return getLevelOptions(module, 'write')
    .map(({ code }) => actionOf(code).replaceAll('_', ' '))
    .join(', ');
}

/**
 * Ticks or unticks some actions of one module. Anything in a module needs `read` to be of use, so
 * ticking ticks `read` too, and unticking `read` clears the module. Access that you do not have
 * yourself is never changed.
 */
export function setPermissions(selected: readonly string[], codes: string[], isOn: boolean, module: ModuleOption) {
  const read = `${module.code}.read`;
  const givable = new Set(module.permissions.filter((option) => option.can_give).map(({ code }) => code));
  const next = new Set(selected);
  if (isOn) {
    for (const code of [...codes, read]) if (givable.has(code)) next.add(code);
  } else {
    for (const code of codes.includes(read) ? givable : codes) if (givable.has(code)) next.delete(code);
  }
  return [...next];
}
