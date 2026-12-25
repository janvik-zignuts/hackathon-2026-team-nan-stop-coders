import type { OrganisationStatus } from './types';

export const STATUS_DISPLAY = {
  pending: { label: 'Pending approval', variant: 'warning' },
  invited: { label: 'Invited', variant: 'sun' },
  active: { label: 'Active', variant: 'success' },
  inactive: { label: 'Deactivated', variant: 'secondary' },
  rejected: { label: 'Rejected', variant: 'destructive' },
} as const satisfies Record<OrganisationStatus, { label: string; variant: string }>;
