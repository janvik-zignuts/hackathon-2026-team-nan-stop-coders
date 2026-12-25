'use client';

import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { PageControls } from '@/components/pageControls';
import { useAuth } from '@/lib/auth/useAuth';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useMembers } from '../api/hooks/useMembers';
import { useRemoveMember } from '../api/hooks/useRemoveMember';
import { useSetMemberStatus } from '../api/hooks/useSetMemberStatus';
import type { Member } from '../types';
import { MemberAccessModal, type MemberAccess } from './memberAccessModal';
import { MembersTableView } from './membersTableView';

export function MembersSection() {
  const { page, pageSize, setPage, setPageSize } = usePagination();
  const { data, error, isPending, isPlaceholderData, refetch } = useMembers({ page, page_size: pageSize });
  useClampPage(isPlaceholderData ? undefined : data?.total);
  const setStatus = useSetMemberStatus();
  const removeMember = useRemoveMember();
  const { session } = useAuth();
  const { can } = usePermissions();

  const [access, setAccess] = useState<MemberAccess | null>(null);
  const [removing, setRemoving] = useState<Member | null>(null);

  const canUpdate = can('team.update');
  const canManageRoles = can('team.manage_roles');

  const toggleStatus = (member: Member) => {
    const status = member.status === 'active' ? 'inactive' : 'active';
    setStatus.mutate(
      { id: member.id, status },
      {
        onSuccess: () => notify.success(status === 'active' ? 'Member activated.' : 'Member deactivated.'),
        onError: (mutationError) => notify.danger(mutationError.message),
      },
    );
  };

  return (
    <>
      <MembersTableView
        members={data?.items}
        isPending={isPending}
        isRefreshing={isPlaceholderData}
        error={error}
        onRetry={() => void refetch()}
        actions={
          canUpdate || canManageRoles
            ? {
                isAllowed: (member) => !member.is_owner && member.user_id !== session?.user.id,
                onChangeRoles: canManageRoles ? (member) => setAccess({ kind: 'roles', member }) : undefined,
                onChangeModules: canUpdate ? (member) => setAccess({ kind: 'modules', member }) : undefined,
                onToggleStatus: canUpdate ? toggleStatus : undefined,
                onRemove: canUpdate ? setRemoving : undefined,
              }
            : undefined
        }
      />

      <PageControls
        page={page}
        pageSize={pageSize}
        total={data?.total}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
      />

      {access && <MemberAccessModal access={access} onClose={() => setAccess(null)} />}

      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remove member"
        description={
          removing
            ? `${removing.name} is logged out and leaves your organisation. You can invite them again.`
            : undefined
        }
        confirmLabel="Remove"
        isConfirming={removeMember.isPending}
        onConfirm={() => {
          if (!removing) return;
          removeMember.mutate(removing.id, {
            onSuccess: () => {
              notify.success('Member removed.');
              setRemoving(null);
            },
            onError: (mutationError) => notify.danger(mutationError.message),
          });
        }}
      />
    </>
  );
}
