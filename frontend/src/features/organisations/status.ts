import type { OrganisationStatus } from './types';

export const STATUS_DISPLAY = {
  invited: { label: 'Invited', variant: 'sun' },
  active: { label: 'Active', variant: 'success' },
  inactive: { label: 'Deactivated', variant: 'secondary' },
} as const satisfies Record<OrganisationStatus, { label: string; variant: string }>;
