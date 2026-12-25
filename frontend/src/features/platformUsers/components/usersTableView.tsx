import { EyeIcon, KeyRoundIcon, SearchXIcon, UserCheckIcon, UserXIcon, UsersIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { formatRecent } from '@/lib/formatDate';

import type { PlatformUser, UserAction } from '../types';
import { UserRoleBadges, UserStatusBadge } from './userBadges';

type Actions = {
  /** The signed-in account cannot deactivate itself. */
  ownId?: string;
  onView: (user: PlatformUser) => void;
  onAction: (action: UserAction, user: PlatformUser) => void;
};

const twoLines = (
  <>
    <Skeleton className="h-4 w-36" />
    <Skeleton className="h-3 w-44" />
  </>
);

const getColumns = (actions?: Actions): DataTableColumn<PlatformUser>[] => [
  {
    id: 'name',
    header: 'Name',
    isRowHeader: true,
    cell: ({ name, email }) => (
      <span className="block wrap-break-word @4xl:max-w-72 @4xl:min-w-40">
        {name}
        <span className="block font-normal text-muted-foreground">{email}</span>
      </span>
    ),
    skeleton: twoLines,
  },
  {
    id: 'organisation',
    header: 'Organisation',
    cell: (user) => (
      <div className="flex flex-col items-start gap-1 wrap-break-word whitespace-normal">
        {user.organisation ? (
          <TextLink href={`/admin/organisations/${encodeURIComponent(user.organisation.id)}`} className="py-0.5">
            {user.organisation.name}
          </TextLink>
        ) : (
          !user.is_platform_admin && <span className="text-muted-foreground">None</span>
        )}
        <span className="flex flex-wrap gap-1 empty:hidden">
          <UserRoleBadges user={user} />
        </span>
      </div>
    ),
    skeleton: twoLines,
  },
  {
    id: 'lastLogin',
    header: 'Last sign-in',
    cell: ({ last_login_at }) =>
      last_login_at ? formatRecent(last_login_at) : <span className="text-muted-foreground">Never</span>,
  },
  {
    id: 'status',
    header: 'Status',
    cell: ({ is_active }) => <UserStatusBadge isActive={is_active} />,
    skeleton: <Skeleton className="h-6 w-24 rounded-full" />,
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    isActions: true,
    cell: (user) => (
      <RowMenu label={`Actions for ${user.name}`}>
        <RowMenuItem icon={<EyeIcon />} onClick={() => actions?.onView(user)}>
          View details
        </RowMenuItem>
        <RowMenuItem icon={<KeyRoundIcon />} onClick={() => actions?.onAction('reset', user)}>
          Send password reset
        </RowMenuItem>
        {!user.is_active && (
          <RowMenuItem icon={<UserCheckIcon />} onClick={() => actions?.onAction('activate', user)}>
            Activate
          </RowMenuItem>
        )}
        {user.is_active && user.id !== actions?.ownId && (
          <RowMenuItem icon={<UserXIcon />} isDanger onClick={() => actions?.onAction('deactivate', user)}>
            Deactivate
          </RowMenuItem>
        )}
      </RowMenu>
    ),
    skeleton: <RowMenuSkeleton />,
  },
];

export type UsersTableViewProps = Actions & {
  users: PlatformUser[] | undefined;
  isPending: boolean;
  isRefreshing?: boolean;
  /** Changes the wording of an empty list. */
  isFiltered: boolean;
  error?: { message: string } | null;
  onRetry: () => void;
  onClearFilters: () => void;
};

export function UsersTableView({
  users,
  isFiltered,
  ownId,
  onView,
  onAction,
  onClearFilters,
  ...tableProps
}: UsersTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Users"
      stackWhenNarrow
      columns={getColumns({ ownId, onView, onAction })}
      data={users}
      getRowId={(user) => user.id}
      emptyState={
        isFiltered ? (
          <EmptyState
            icon={<SearchXIcon />}
            title="No matches"
            description="Try another search or filter."
            actions={
              <Button type="button" variant="outline" onClick={onClearFilters}>
                Clear filters
              </Button>
            }
          />
        ) : (
          <EmptyState icon={<UsersIcon />} title="No users yet" description="People appear here once they join." />
        )
      }
    />
  );
}

/** The loading table on its own, for a Suspense fallback. */
export function UsersTableSkeleton() {
  return (
    <DataTable
      caption="Users"
      stackWhenNarrow
      columns={getColumns()}
      data={undefined}
      getRowId={(user) => user.id}
      emptyState={null}
      isPending
    />
  );
}
