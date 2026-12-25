import { BanIcon, BlocksIcon, CheckIcon, ShieldIcon, Trash2Icon, UsersIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { getInitials, Initials } from '@/components/initials';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { formatDay } from '@/lib/formatDate';

import type { Member } from '../types';

export type MemberActions = {
  /** False for the owner and for yourself. */
  isAllowed: (member: Member) => boolean;
  /** An action that you may not take is left out. */
  onChangeRoles?: (member: Member) => void;
  onChangeModules?: (member: Member) => void;
  onToggleStatus?: (member: Member) => void;
  onRemove?: (member: Member) => void;
};

function MemberMenu({ member, actions }: { member: Member; actions: MemberActions }) {
  const { onChangeRoles, onChangeModules, onToggleStatus, onRemove } = actions;
  const isActive = member.status === 'active';
  return (
    <RowMenu label={`Actions for ${member.name}`}>
      {onChangeRoles && (
        <RowMenuItem icon={<ShieldIcon />} onClick={() => onChangeRoles(member)}>
          Change roles
        </RowMenuItem>
      )}
      {onChangeModules && (
        <RowMenuItem icon={<BlocksIcon />} onClick={() => onChangeModules(member)}>
          Module access
        </RowMenuItem>
      )}
      {onToggleStatus && (
        <RowMenuItem icon={isActive ? <BanIcon /> : <CheckIcon />} onClick={() => onToggleStatus(member)}>
          {isActive ? 'Deactivate' : 'Activate'}
        </RowMenuItem>
      )}
      {onRemove && (
        <RowMenuItem icon={<Trash2Icon />} isDanger onClick={() => onRemove(member)}>
          Remove
        </RowMenuItem>
      )}
    </RowMenu>
  );
}

function getColumns(actions?: MemberActions): DataTableColumn<Member>[] {
  const columns: DataTableColumn<Member>[] = [
    {
      id: 'member',
      header: 'Member',
      width: 'w-[34%]',
      isRowHeader: true,
      cell: (member) => (
        <div className="flex items-center gap-3">
          <Initials className="size-10 shrink-0">{getInitials(member.name)}</Initials>
          <div className="min-w-0">
            <p className="font-bold wrap-anywhere">{member.name}</p>
            <p className="text-sm font-normal wrap-anywhere text-muted-foreground">{member.email}</p>
          </div>
        </div>
      ),
      skeleton: <Skeleton className="h-10 w-52" />,
    },
    {
      id: 'role',
      header: 'Role',
      align: 'center',
      width: 'w-[28%]',
      cell: (member) => (
        <div className="flex flex-wrap justify-center gap-1.5">
          {member.is_owner && <Badge variant="sun">Owner</Badge>}
          {member.roles.map(({ id, name }) => (
            <Badge key={id} variant="secondary">
              {name}
            </Badge>
          ))}
        </div>
      ),
    },
    {
      id: 'status',
      header: 'Status',
      align: 'center',
      width: 'w-[15%]',
      cell: ({ status }) => (
        <Badge variant={status === 'active' ? 'success' : 'secondary'}>
          {status === 'active' ? 'Active' : 'Inactive'}
        </Badge>
      ),
      skeleton: <Skeleton className="h-6 w-20 rounded-full" />,
    },
    { id: 'added', header: 'Added', width: 'w-[15%]', cell: (member) => formatDay(member.joined_at) },
  ];
  if (!actions) return columns;

  return [
    ...columns,
    {
      id: 'actions',
      header: 'Actions',
      width: 'w-[8%]',
      align: 'center',
      isActions: true,
      cell: (member) => actions.isAllowed(member) && <MemberMenu member={member} actions={actions} />,
      skeleton: <RowMenuSkeleton />,
    },
  ];
}

export type MembersTableViewProps = {
  members: Member[] | undefined;
  isPending: boolean;
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** Omit to hide the actions. */
  actions?: MemberActions;
};

export function MembersTableView({ members, actions, ...tableProps }: MembersTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      stackWhenNarrow
      caption="Members"
      columns={getColumns(actions)}
      data={members}
      getRowId={(member) => member.id}
      emptyState={<EmptyState icon={<UsersIcon />} title="No members yet" />}
    />
  );
}
