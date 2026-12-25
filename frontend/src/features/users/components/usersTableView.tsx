import { BanIcon, CheckIcon, Trash2Icon, UsersIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowAction, RowActions, RowActionsSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';

import type { Member } from '../types';

type Actions = {
  /** False for the owner and for yourself. */
  isAllowed: (member: Member) => boolean;
  onToggleStatus: (member: Member) => void;
  onRemove: (member: Member) => void;
  isBusy: boolean;
};

function getColumns(actions?: Actions): DataTableColumn<Member>[] {
  const columns: DataTableColumn<Member>[] = [
    {
      id: 'name',
      header: 'Name',
      isRowHeader: true,
      cell: (member) => member.name,
      skeleton: <Skeleton className="h-4 w-36" />,
    },
    { id: 'email', header: 'Email', cell: (member) => member.email, skeleton: <Skeleton className="h-4 w-48" /> },
    { id: 'role', header: 'Role', cell: (member) => member.roles.map(({ name }) => name).join(', ') },
    {
      id: 'status',
      header: 'Status',
      cell: ({ status }) => (
        <Badge variant={status === 'active' ? 'success' : 'secondary'}>
          {status === 'active' ? 'Active' : 'Inactive'}
        </Badge>
      ),
      skeleton: <Skeleton className="h-6 w-20 rounded-full" />,
    },
  ];
  if (!actions) return columns;

  return [
    ...columns,
    {
      id: 'actions',
      header: 'Actions',
      align: 'end',
      cell: (member) =>
        actions.isAllowed(member) && (
          <RowActions>
            <RowAction
              icon={member.status === 'active' ? <BanIcon /> : <CheckIcon />}
              disabled={actions.isBusy}
              onClick={() => actions.onToggleStatus(member)}
            >
              {member.status === 'active' ? 'Deactivate' : 'Activate'} <span className="sr-only">{member.name}</span>
            </RowAction>
            <RowAction icon={<Trash2Icon />} isDanger onClick={() => actions.onRemove(member)}>
              Remove <span className="sr-only">{member.name}</span>
            </RowAction>
          </RowActions>
        ),
      skeleton: <RowActionsSkeleton />,
    },
  ];
}

export type UsersTableViewProps = {
  members: Member[] | undefined;
  isPending: boolean;
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** Omit to hide the actions. */
  actions?: Actions;
};

export function UsersTableView({ members, actions, ...tableProps }: UsersTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Users"
      columns={getColumns(actions)}
      data={members}
      getRowId={(member) => member.id}
      emptyState={<EmptyState icon={<UsersIcon />} title="No users yet" />}
    />
  );
}
