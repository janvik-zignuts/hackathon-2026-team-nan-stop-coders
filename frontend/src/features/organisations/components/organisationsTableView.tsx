import { format } from 'date-fns';
import { Building2Icon, CheckIcon, SearchXIcon, SendIcon, XIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowAction, RowActions, RowActionsSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';

import { STATUS_DISPLAY } from '../status';
import type { Organisation } from '../types';

type Actions = {
  onApprove: (organisation: Organisation) => void;
  onReject: (organisation: Organisation) => void;
  onResendInvite: (organisation: Organisation) => void;
  onCancelInvite: (organisation: Organisation) => void;
};

const getColumns = (actions?: Actions): DataTableColumn<Organisation>[] => [
  {
    id: 'name',
    header: 'Organisation',
    isRowHeader: true,
    cell: ({ name, industry }) => (
      <>
        {name}
        {industry && <span className="block font-normal text-muted-foreground">{industry}</span>}
      </>
    ),
    skeleton: (
      <>
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-3 w-24" />
      </>
    ),
  },
  {
    id: 'owner',
    header: 'Owner',
    cell: ({ owner }) =>
      owner ? (
        <>
          {owner.name}
          <span className="block text-muted-foreground">{owner.email}</span>
        </>
      ) : (
        <span className="text-muted-foreground">Not joined yet</span>
      ),
    skeleton: (
      <>
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-3 w-44" />
      </>
    ),
  },
  { id: 'joinMethod', header: 'Joined by', cell: (row) => (row.join_method === 'request' ? 'Request' : 'Invite') },
  { id: 'createdAt', header: 'Created', cell: (row) => format(new Date(row.created_at), 'd MMM yyyy') },
  {
    id: 'status',
    header: 'Status',
    cell: ({ status }) => <Badge variant={STATUS_DISPLAY[status].variant}>{STATUS_DISPLAY[status].label}</Badge>,
    skeleton: <Skeleton className="h-6 w-28 rounded-full" />,
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    // The API approves pending and rejected requests, and rejects only pending ones.
    cell: (organisation) => (
      <RowActions>
        {(organisation.status === 'pending' || organisation.status === 'rejected') && (
          <RowAction icon={<CheckIcon />} onClick={() => actions?.onApprove(organisation)}>
            Approve <span className="sr-only">{organisation.name}</span>
          </RowAction>
        )}
        {organisation.status === 'invited' && (
          <>
            <RowAction icon={<SendIcon />} onClick={() => actions?.onResendInvite(organisation)}>
              Resend invite <span className="sr-only">to {organisation.name}</span>
            </RowAction>
            <RowAction icon={<XIcon />} isDanger onClick={() => actions?.onCancelInvite(organisation)}>
              Cancel invite <span className="sr-only">to {organisation.name}</span>
            </RowAction>
          </>
        )}
        {organisation.status === 'pending' && (
          <RowAction icon={<XIcon />} isDanger onClick={() => actions?.onReject(organisation)}>
            Reject <span className="sr-only">{organisation.name}</span>
          </RowAction>
        )}
      </RowActions>
    ),
    skeleton: <RowActionsSkeleton />,
  },
];

export type OrganisationsTableViewProps = Actions & {
  organisations: Organisation[] | undefined;
  isPending: boolean;
  isRefreshing?: boolean;
  /** Changes the wording of an empty list. */
  isFiltered: boolean;
  error?: { message: string } | null;
  onRetry: () => void;
};

export function OrganisationsTableView({
  organisations,
  isFiltered,
  onApprove,
  onReject,
  onResendInvite,
  onCancelInvite,
  ...tableProps
}: OrganisationsTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Organisations"
      columns={getColumns({ onApprove, onReject, onResendInvite, onCancelInvite })}
      data={organisations}
      getRowId={(organisation) => organisation.id}
      emptyState={
        isFiltered ? (
          <EmptyState icon={<SearchXIcon />} title="No matches" description="Try another search or status." />
        ) : (
          <EmptyState icon={<Building2Icon />} title="No organisations yet" description="Invite one to get started." />
        )
      }
    />
  );
}

/** The loading table on its own, for a Suspense fallback. */
export function OrganisationsTableSkeleton() {
  return (
    <DataTable
      caption="Organisations"
      columns={getColumns()}
      data={undefined}
      getRowId={(organisation) => organisation.id}
      emptyState={null}
      isPending
    />
  );
}
