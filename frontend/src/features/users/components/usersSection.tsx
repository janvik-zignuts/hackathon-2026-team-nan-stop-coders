'use client';

import { useState } from 'react';
import { toast } from 'sonner';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useDeleteUser } from '../api/hooks/useDeleteUser';
import { useUsers } from '../api/hooks/useUsers';
import type { User } from '../types';
import { UserForm } from './userForm';
import { UsersTableView } from './usersTableView';

// undefined: closed. null: creating a user. User: editing that user.
type FormTarget = User | null | undefined;

// The only file here that knows about both the data and the view.
export function UsersSection() {
  const { data, error, isPending, refetch } = useUsers();
  const deleteUser = useDeleteUser();
  const { can } = usePermissions();

  const [formTarget, setFormTarget] = useState<FormTarget>(undefined);
  const [deletingUser, setDeletingUser] = useState<User | null>(null);

  return (
    <>
      <Can permissions={['users:create']}>
        <div className="flex justify-end">
          <Button type="button" onClick={() => setFormTarget(null)}>
            Add user
          </Button>
        </div>
      </Can>

      <UsersTableView
        users={data}
        isPending={isPending}
        error={error}
        onRetry={() => void refetch()}
        onEdit={can('users:update') ? setFormTarget : undefined}
        onDelete={can('users:delete') ? setDeletingUser : undefined}
      />

      <Modal
        open={formTarget !== undefined}
        onOpenChange={(open) => !open && setFormTarget(undefined)}
        title={formTarget ? 'Edit user' : 'Add user'}
      >
        <UserForm user={formTarget ?? undefined} onSuccess={() => setFormTarget(undefined)} />
      </Modal>

      <ConfirmDialog
        open={!!deletingUser}
        onOpenChange={(open) => !open && setDeletingUser(null)}
        title="Delete user"
        description={deletingUser ? `This permanently deletes ${deletingUser.name}.` : undefined}
        confirmLabel="Delete"
        isConfirming={deleteUser.isPending}
        onConfirm={() => {
          if (!deletingUser) return;
          deleteUser.mutate(deletingUser.id, {
            onSuccess: () => {
              toast.success('User deleted.');
              setDeletingUser(null);
            },
            onError: (mutationError) => toast.error(mutationError.message),
          });
        }}
      />
    </>
  );
}
