import type { AccessRule } from '@/lib/rbac/access';

/** Creating and copying make an empty draft. Someone who cannot change it afterwards could do nothing with it. */
export const CREATE_RULE = { permissions: ['campaigns.create', 'campaigns.update'] } satisfies AccessRule;
