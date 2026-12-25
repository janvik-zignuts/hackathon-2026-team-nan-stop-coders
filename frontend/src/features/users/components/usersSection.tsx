'use client';

import { PlusIcon } from 'lucide-react';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { InviteLinkView } from '@/components/inviteLinkView';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { Button } from '@/components/ui/button';
import { copyLink } from '@/lib/copyLink';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { getPageCount } from '@/lib/pagination';
import { useAuth } from '@/lib/auth/useAuth';
import { Can } from '@/lib/rbac/can';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useMembers } from '../api/hooks/useMembers';
import { useRemoveMember } from '../api/hooks/useRemoveMember';
import { useSetMemberStatus } from '../api/hooks/useSetMemberStatus';
import type { InviteLink, Member } from '../types';
import { InviteMemberForm } from './inviteMemberForm';
import { UsersTableView } from './usersTableView';

// The only file here that knows about both the data and the view.
export function UsersSection() {
  const { page, pageSize, setPage } = usePagination();
  const { data, error, isPending, isPlaceholderData, refetch } = useMembers({ page, page_size: pageSize });
  useClampPage(isPlaceholderData ? undefined : data?.total);
  const setStatus = useSetMemberStatus();
  const removeMember = useRemoveMember();
  const { session } = useAuth();
  const { can } = usePermissions();

  const [isInviting, setIsInviting] = useState(false);
  const [invite, setInvite] = useState<InviteLink | null>(null);
  const [removing, setRemoving] = useState<Member | null>(null);

  const pageCount = data ? getPageCount(data.total, pageSize) : 1;

  const closeInvite = () => {
    setIsInviting(false);
    setInvite(null);
  };

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2>Your team</h2>
        <Can permissions={['team.invite']}>
          <Button type="button" onClick={() => setIsInviting(true)}>
            <PlusIcon aria-hidden />
            Invite a member
          </Button>
        </Can>
      </div>

      <UsersTableView
        members={data?.items}
        isPending={isPending}
        isRefreshing={isPlaceholderData}
        error={error}
        onRetry={() => void refetch()}
        actions={
          can('team.update')
            ? {
                isAllowed: (member) => !member.is_owner && member.user_id !== session?.user.id,
                isBusy: setStatus.isPending,
                onRemove: setRemoving,
                onToggleStatus: (member) => {
                  const status = member.status === 'active' ? 'inactive' : 'active';
                  setStatus.mutate(
                    { id: member.id, status },
                    {
                      onSuccess: () => notify.success(status === 'active' ? 'User activated.' : 'User deactivated.'),
                      onError: (mutationError) => notify.danger(mutationError.message),
                    },
                  );
                },
              }
            : undefined
        }
      />

      <PageControls page={page} pageCount={pageCount} onPageChange={setPage} />

      <Modal
        open={isInviting}
        onOpenChange={(open) => !open && closeInvite()}
        title="Invite a member"
        description={
          invite
            ? 'No email is sent. Copy this link now: it is shown only once, works once and lasts 7 days.'
            : 'You get a link to send to this person.'
        }
      >
        {invite ? (
          <InviteLinkView
            link={invite.invite_link}
            onCopy={() => void copyLink(invite.invite_link)}
            onDone={closeInvite}
          />
        ) : (
          <InviteMemberForm onInvited={setInvite} />
        )}
      </Modal>

      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remove user"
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
              notify.success('User removed.');
              setRemoving(null);
            },
            onError: (mutationError) => notify.danger(mutationError.message),
          });
        }}
      />
    </>
  );
}
