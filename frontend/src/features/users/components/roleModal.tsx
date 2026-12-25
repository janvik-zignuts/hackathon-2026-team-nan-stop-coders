'use client';

import { AsyncContent } from '@/components/asyncContent';
import { Modal } from '@/components/modal';

import { useAccessOptions } from '../api/hooks/useAccessOptions';
import type { Role } from '../types';
import { PermissionPicker } from './permissionPicker';
import { RoleForm } from './roleForm';

export type RoleDialog = { kind: 'create' } | { kind: 'view' | 'edit'; role: Role };

export function RoleModal({ dialog, onClose }: { dialog: RoleDialog; onClose: () => void }) {
  const { data, error, refetch } = useAccessOptions();
  const role = dialog.kind === 'create' ? undefined : dialog.role;
  const title = { create: 'Create custom role', edit: 'Edit role', view: role?.name ?? '' }[dialog.kind];
  const description =
    dialog.kind === 'view'
      ? (role?.description ?? 'What this role can do.')
      : 'Tick what this role can do. Write and Delete also give Read.';

  return (
    <Modal open onOpenChange={(open) => !open && onClose()} size="lg" title={title} description={description}>
      <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading permissions…">
        {({ modules }) =>
          dialog.kind === 'view' ? (
            <PermissionPicker modules={modules} value={dialog.role.permissions} />
          ) : (
            <RoleForm modules={modules} role={role} onSaved={onClose} />
          )
        }
      </AsyncContent>
    </Modal>
  );
}
