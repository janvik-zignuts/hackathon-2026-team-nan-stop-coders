import { format } from 'date-fns';
import {
  Building2Icon,
  EyeIcon,
  GiftIcon,
  PauseIcon,
  PencilIcon,
  PlayIcon,
  SearchXIcon,
  SendIcon,
  Trash2Icon,
  XIcon,
} from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';

import { STATUS_DISPLAY } from '../status';
import type { Organisation } from '../types';
import type { OrganisationAction } from './organisationActionDialogs';

type Actions = {
  onEdit: (organisation: Organisation) => void;
  onAction: (action: OrganisationAction, organisation: Organisation) => void;
  onResendInvite: (organisation: Organisation) => void;
  onCancelInvite: (organisation: Organisation) => void;
};

const getColumns = (actions?: Actions): DataTableColumn<Organisation>[] => [
  {
    id: 'name',
    header: 'Organisation',
    isRowHeader: true,
    cell: ({ id, name, industry }) => (
      <span className="block wrap-break-word @4xl:max-w-72 @4xl:min-w-40">
        <Link
          href={`/admin/organisations/${id}`}
          className="inline-block py-1 text-primary underline underline-offset-4 hover:text-primary-hover"
        >
          {name}
        </Link>
        {industry && <span className="block font-normal text-muted-foreground">{industry}</span>}
      </span>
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
  { id: 'joinMethod', header: 'Joined by', cell: (row) => (row.join_method === 'request' ? 'Registration' : 'Invite') },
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
    isActions: true,
    cell: (organisation) => (
      <RowMenu label={`Actions for ${organisation.name}`}>
        <RowMenuItem icon={<EyeIcon />} href={`/admin/organisations/${organisation.id}`}>
          View details
        </RowMenuItem>
        <RowMenuItem icon={<PencilIcon />} onClick={() => actions?.onEdit(organisation)}>
          Edit
        </RowMenuItem>
        <RowMenuItem icon={<GiftIcon />} onClick={() => actions?.onAction('plan', organisation)}>
          Give a plan
        </RowMenuItem>
        {organisation.status === 'active' && (
          <RowMenuItem icon={<PauseIcon />} onClick={() => actions?.onAction('deactivate', organisation)}>
            Deactivate
          </RowMenuItem>
        )}
        {organisation.status === 'inactive' && (
          <RowMenuItem icon={<PlayIcon />} onClick={() => actions?.onAction('activate', organisation)}>
            Activate
          </RowMenuItem>
        )}
        {/* For an invited one, cancelling the invite removes it. */}
        {organisation.status !== 'invited' && (
          <RowMenuItem icon={<Trash2Icon />} isDanger onClick={() => actions?.onAction('delete', organisation)}>
            Delete
          </RowMenuItem>
        )}
        {organisation.status === 'invited' && (
          <>
            <RowMenuItem icon={<SendIcon />} onClick={() => actions?.onResendInvite(organisation)}>
              Resend invite
            </RowMenuItem>
            <RowMenuItem icon={<XIcon />} isDanger onClick={() => actions?.onCancelInvite(organisation)}>
              Cancel invite
            </RowMenuItem>
          </>
        )}
      </RowMenu>
    ),
    skeleton: <RowMenuSkeleton />,
  },
];

export type OrganisationsTableViewProps = Actions & {
  organisations: Organisation[] | undefined;
  isPending: boolean;
  /** Changes the wording of an empty list. */
  isFiltered: boolean;
  error?: { message: string } | null;
  onRetry: () => void;
};

export function OrganisationsTableView({
  organisations,
  isFiltered,
  onEdit,
  onAction,
  onResendInvite,
  onCancelInvite,
  ...tableProps
}: OrganisationsTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Organisations"
      stackWhenNarrow
      columns={getColumns({ onEdit, onAction, onResendInvite, onCancelInvite })}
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
      stackWhenNarrow
      columns={getColumns()}
      data={undefined}
      getRowId={(organisation) => organisation.id}
      emptyState={null}
      isPending
    />
  );
}
