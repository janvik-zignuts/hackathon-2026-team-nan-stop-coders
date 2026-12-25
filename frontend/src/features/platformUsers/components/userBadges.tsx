import { Badge } from '@/components/ui/badge';

import type { PlatformUser } from '../types';

export function UserStatusBadge({ isActive }: { isActive: boolean }) {
  return <Badge variant={isActive ? 'success' : 'secondary'}>{isActive ? 'Active' : 'Deactivated'}</Badge>;
}

/** What is special about the account inside the platform or its organisation. */
export function UserRoleBadges({ user }: { user: PlatformUser }) {
  return (
    <>
      {user.is_platform_admin && <Badge variant="sun">Platform admin</Badge>}
      {user.organisation?.is_owner && <Badge variant="sun">Owner</Badge>}
      {user.organisation?.member_status === 'inactive' && <Badge variant="warning">Off in organisation</Badge>}
    </>
  );
}
