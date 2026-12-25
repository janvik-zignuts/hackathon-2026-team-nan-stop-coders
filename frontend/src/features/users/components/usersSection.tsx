'use client';

import { PlusIcon } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { getPageCount } from '@/lib/pagination';
import { useAuth } from '@/lib/auth/useAuth';
import { Can } from '@/lib/rbac/can';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useMembers } from '../api/hooks/useMembers';
import { useRemoveMember } from '../api/hooks/useRemoveMember';
import { useSetMemberStatus } from '../api/hooks/useSetMemberStatus';
import type { InviteLink, Member } from '../types';
import { InviteLinkView } from './inviteLinkView';
import { InviteMemberForm } from './inviteMemberForm';
import { UsersTableView } from './usersTableView';

// The only file here that knows about both the data and the view.
export function UsersSection() {
  const { page, pageSize, setPage } = usePagination();
  const { data, error, isPlaceholderData, refetch } = useMembers({ page, page_size: pageSize });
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

  const copyLink = async (link: string) => {
    try {
      await navigator.clipboard.writeText(link);
      toast.success('Link copied.');
    } catch {
      toast.error('Could not copy. Select the link and copy it.');
    }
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
                      onSuccess: () => toast.success(status === 'active' ? 'User activated.' : 'User deactivated.'),
                      onError: (mutationError) => toast.error(mutationError.message),
                    },
                  );
                },
              }
            : undefined
        }
      />

      {pageCount > 1 && (
        <nav aria-label="Pages" className="flex items-center justify-end gap-3">
          <Button type="button" variant="outline" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>
            Previous
          </Button>
          <span>
            Page {page} of {pageCount}
          </span>
          <Button
            type="button"
            variant="outline"
            disabled={page >= pageCount}
            onClick={() => setPage((value) => value + 1)}
          >
            Next
          </Button>
        </nav>
      )}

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
              toast.success('User removed.');
              setRemoving(null);
            },
            onError: (mutationError) => toast.error(mutationError.message),
          });
        }}
      />
    </>
  );
}
