import { LoaderCircleIcon, MailIcon, RefreshCwIcon, XIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowAction, RowActions, RowActionsSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { formatDay } from '@/lib/formatDate';

import type { Invite, InviteStatus } from '../types';

export const STATUS_LABELS: Record<InviteStatus, string> = {
  pending: 'Pending',
  expired: 'Expired',
  accepted: 'Accepted',
  cancelled: 'Cancelled',
};

const STATUS_BADGES = {
  pending: 'warning',
  expired: 'destructive',
  accepted: 'success',
  cancelled: 'secondary',
} as const;

/** Only an invite that can still be used can be sent again or cancelled. */
const isOpen = ({ status }: Invite) => status === 'pending' || status === 'expired';

export type InviteActions = {
  onRenew: (invite: Invite) => void;
  onCancel: (invite: Invite) => void;
  /** The invite being sent again. All actions wait for it. */
  renewingId: string | undefined;
};

function getColumns(actions?: InviteActions): DataTableColumn<Invite>[] {
  const columns: DataTableColumn<Invite>[] = [
    {
      id: 'email',
      header: 'Email',
      isRowHeader: true,
      cell: (invite) => (
        <div className="min-w-0">
          <p className="font-bold wrap-anywhere">{invite.email}</p>
          {invite.invited_by_name && (
            <p className="text-sm font-normal text-muted-foreground">Invited by {invite.invited_by_name}</p>
          )}
        </div>
      ),
      skeleton: <Skeleton className="h-10 w-52" />,
    },
    {
      id: 'role',
      header: 'Role',
      align: 'center',
      cell: (invite) => <Badge variant="secondary">{invite.role.name}</Badge>,
    },
    {
      id: 'status',
      header: 'Status',
      align: 'center',
      cell: ({ status }) => <Badge variant={STATUS_BADGES[status]}>{STATUS_LABELS[status]}</Badge>,
      skeleton: <Skeleton className="h-6 w-20 rounded-full" />,
    },
    {
      id: 'expires',
      header: 'Link expires',
      // A used or cancelled link has no expiry worth showing.
      cell: (invite) => (isOpen(invite) ? formatDay(invite.expires_at) : '—'),
    },
  ];
  if (!actions) return columns;

  return [
    ...columns,
    {
      id: 'actions',
      header: 'Actions',
      align: 'end',
      isActions: true,
      cell: (invite) => {
        if (!isOpen(invite)) return null;
        const isRenewing = actions.renewingId === invite.id;
        const isBusy = actions.renewingId !== undefined;
        return (
          <RowActions>
            <RowAction
              icon={
                isRenewing ? (
                  <LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />
                ) : (
                  <RefreshCwIcon />
                )
              }
              disabled={isBusy}
              aria-busy={isRenewing}
              onClick={() => actions.onRenew(invite)}
            >
              {isRenewing ? 'Sending…' : 'Re-invite'} <span className="sr-only">{invite.email}</span>
            </RowAction>
            <RowAction icon={<XIcon />} isDanger disabled={isBusy} onClick={() => actions.onCancel(invite)}>
              Cancel <span className="sr-only">invite for {invite.email}</span>
            </RowAction>
          </RowActions>
        );
      },
      skeleton: <RowActionsSkeleton />,
    },
  ];
}

export type InvitesTableViewProps = {
  invites: Invite[] | undefined;
  isPending: boolean;
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** Omit to hide the actions. */
  actions?: InviteActions;
};

export function InvitesTableView({ invites, actions, ...tableProps }: InvitesTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      stackWhenNarrow
      caption="Invites"
      // No empty Actions column when nothing on the page can be acted on.
      columns={getColumns(!invites || invites.some(isOpen) ? actions : undefined)}
      data={invites}
      getRowId={(invite) => invite.id}
      emptyState={<EmptyState icon={<MailIcon />} title="No invites to show" />}
    />
  );
}
