import { KeyRoundIcon, UserCheckIcon, UserXIcon } from 'lucide-react';

import { KeyValueList } from '@/components/keyValueList';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay, formatRecent } from '@/lib/formatDate';

import type { PlatformUserDetail, UserAction } from '../types';
import { UserRoleBadges, UserStatusBadge } from './userBadges';

type UserDetailsViewProps = {
  user: PlatformUserDetail;
  /** The signed-in account cannot deactivate itself. */
  isOwnAccount: boolean;
  onAction: (action: UserAction) => void;
};

export function UserDetailsView({ user, isOwnAccount, onAction }: UserDetailsViewProps) {
  const { organisation, locked_until: lockedUntil } = user;
  const isLocked = !!lockedUntil && new Date(lockedUntil) > new Date();
  const id = encodeURIComponent(user.id);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-2">
        <UserStatusBadge isActive={user.is_active} />
        <UserRoleBadges user={user} />
        {isLocked && <Badge variant="destructive">Locked</Badge>}
      </div>

      <KeyValueList
        items={[
          { label: 'Email', value: user.email },
          { label: 'Phone', value: user.phone || 'Not set' },
          {
            label: 'Organisation',
            value: organisation ? (
              <TextLink href={`/admin/organisations/${encodeURIComponent(organisation.id)}`} className="py-0.5">
                {organisation.name}
              </TextLink>
            ) : (
              'None'
            ),
          },
          { label: 'Roles', value: user.roles.join(', ') || 'None' },
          { label: 'Last sign-in', value: user.last_login_at ? formatRecent(user.last_login_at) : 'Never' },
          ...(isLocked ? [{ label: 'Locked until', value: formatRecent(lockedUntil) }] : []),
          { label: 'Created', value: formatDay(user.created_at) },
        ]}
      />

      <div className="flex flex-wrap gap-x-5">
        <TextLink href={`/admin/activity?actor_id=${id}`}>Changes they made</TextLink>
        <TextLink href={`/admin/activity?entity_id=${id}`}>Changes to this account</TextLink>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="secondary" onClick={() => onAction('reset')}>
          <KeyRoundIcon aria-hidden />
          Send password reset
        </Button>
        {!user.is_active && (
          <Button type="button" onClick={() => onAction('activate')}>
            <UserCheckIcon aria-hidden />
            Activate
          </Button>
        )}
        {user.is_active && !isOwnAccount && (
          <Button type="button" variant="outline-destructive" onClick={() => onAction('deactivate')}>
            <UserXIcon aria-hidden />
            Deactivate
          </Button>
        )}
      </div>

      <ModalFooter>
        <ModalCancel>Close</ModalCancel>
      </ModalFooter>
    </div>
  );
}
