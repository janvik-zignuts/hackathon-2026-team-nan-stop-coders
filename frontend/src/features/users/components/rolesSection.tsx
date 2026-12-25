'use client';

import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { useAuth } from '@/lib/auth/useAuth';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { canGiveRole } from '../access';
import { useAccessOptions } from '../api/hooks/useAccessOptions';
import { useDeleteRole } from '../api/hooks/useDeleteRole';
import { useRoles } from '../api/hooks/useRoles';
import type { Role } from '../types';
import { RolesTableView } from './rolesTableView';
import type { RoleDialog } from './roleModal';

export function RolesSection({ onOpen }: { onOpen: (dialog: RoleDialog) => void }) {
  const roles = useRoles();
  const deleteRole = useDeleteRole();
  const { can } = usePermissions();
  const [deleting, setDeleting] = useState<Role | null>(null);
  const access = useAccessOptions();
  const { session } = useAuth();

  // The owner can change every role. Others cannot change a role they have, or one that allows more than they do.
  const canChange = (role: Role) =>
    can('team.manage_roles') &&
    !!session &&
    (session.is_owner ||
      (!session.roles.some(({ id }) => id === role.id) && canGiveRole(role, access.data?.modules ?? [])));

  return (
    <>
      <RolesTableView
        // Your own roles first: they are the ones you can change.
        roles={roles.data?.items.toSorted((a, b) => Number(a.is_system) - Number(b.is_system))}
        isPending={roles.isPending || access.isPending}
        error={roles.error ?? access.error}
        onRetry={() => {
          void roles.refetch();
          void access.refetch();
        }}
        onView={(role) => onOpen({ kind: 'view', role })}
        canChange={canChange}
        onEdit={(role) => onOpen({ kind: 'edit', role })}
        onDelete={setDeleting}
      />

      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(open) => !open && setDeleting(null)}
        title="Delete role"
        description={
          deleting
            ? `"${deleting.name}" is deleted for good${deleting.is_system ? ', and this built-in role does not come back' : ''}. A role used by a member or an open invite cannot be deleted.`
            : undefined
        }
        confirmLabel="Delete"
        isConfirming={deleteRole.isPending}
        onConfirm={() => {
          if (!deleting) return;
          deleteRole.mutate(deleting.id, {
            onSuccess: () => {
              notify.success('Role deleted.');
              setDeleting(null);
            },
            onError: (mutationError) => {
              notify.danger(mutationError.message);
              setDeleting(null);
            },
          });
        }}
      />
    </>
  );
}
