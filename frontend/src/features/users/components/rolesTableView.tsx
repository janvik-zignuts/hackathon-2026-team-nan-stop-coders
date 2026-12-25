import { EyeIcon, PencilIcon, ShieldIcon, Trash2Icon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { plural } from '@/lib/plural';

import type { Role } from '../types';

type Actions = {
  onView: (role: Role) => void;
  /** False hides edit and delete: you may not change this role. */
  canChange: (role: Role) => boolean;
  onEdit: (role: Role) => void;
  onDelete: (role: Role) => void;
};

function getColumns({ onView, canChange, onEdit, onDelete }: Actions) {
  const columns: DataTableColumn<Role>[] = [
    {
      id: 'role',
      header: 'Role',
      width: 'w-[22%]',
      isRowHeader: true,
      cell: (role) => <span className="font-bold wrap-anywhere">{role.name}</span>,
      skeleton: <Skeleton className="h-4 w-32" />,
    },
    {
      id: 'description',
      header: 'Description',
      width: 'w-[44%]',
      cell: (role) => (
        <p className="min-w-56 wrap-break-word whitespace-normal text-muted-foreground">{role.description ?? '—'}</p>
      ),
      skeleton: <Skeleton className="h-4 w-64" />,
    },
    {
      id: 'type',
      header: 'Type',
      align: 'center',
      width: 'w-[14%]',
      // One width, so the two kinds line up down the column.
      cell: (role) => (
        <Badge variant={role.is_system ? 'secondary' : 'sun'} className="w-24">
          {role.is_system ? 'Built-in' : 'Custom'}
        </Badge>
      ),
      skeleton: <Skeleton className="h-6 w-20 rounded-full" />,
    },
    { id: 'members', header: 'Members', width: 'w-[12%]', cell: (role) => plural(role.member_count, 'member') },
    {
      id: 'actions',
      header: 'Actions',
      width: 'w-[8%]',
      align: 'center',
      isActions: true,
      cell: (role) => (
        <RowMenu label={`Actions for ${role.name}`}>
          <RowMenuItem icon={<EyeIcon />} onClick={() => onView(role)}>
            View
          </RowMenuItem>
          {canChange(role) && (
            <>
              <RowMenuItem icon={<PencilIcon />} onClick={() => onEdit(role)}>
                Edit
              </RowMenuItem>
              <RowMenuItem icon={<Trash2Icon />} isDanger onClick={() => onDelete(role)}>
                Delete
              </RowMenuItem>
            </>
          )}
        </RowMenu>
      ),
      skeleton: <RowMenuSkeleton />,
    },
  ];
  return columns;
}

type RolesTableViewProps = Actions & {
  roles: Role[] | undefined;
  isPending: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
};

export function RolesTableView({ roles, isPending, error, onRetry, ...actions }: RolesTableViewProps) {
  return (
    <DataTable
      stackWhenNarrow
      caption="Roles"
      columns={getColumns(actions)}
      data={roles}
      getRowId={(role) => role.id}
      isPending={isPending}
      error={error}
      onRetry={onRetry}
      skeletonRows={4}
      emptyState={<EmptyState icon={<ShieldIcon />} title="No roles yet" />}
    />
  );
}
