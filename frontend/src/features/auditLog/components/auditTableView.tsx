import { EyeIcon, HistoryIcon, SearchXIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowAction, RowActions } from '@/components/rowActions';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';

import { actionLabel, actorLabel, entityLabel, formatEventTime } from '../labels';
import type { AuditEvent } from '../types';

const getColumns = (onView?: (event: AuditEvent) => void): DataTableColumn<AuditEvent>[] => [
  {
    id: 'action',
    header: 'Action',
    isRowHeader: true,
    cell: ({ action, entity_type }) => (
      <span className="block wrap-break-word whitespace-normal @4xl:min-w-40">
        {actionLabel(action)}
        <span className="block font-normal text-muted-foreground">{entityLabel(entity_type)}</span>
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
    id: 'actor',
    header: 'By',
    cell: ({ actor_name }) => <span className="wrap-break-word whitespace-normal">{actorLabel(actor_name)}</span>,
  },
  {
    id: 'organisation',
    header: 'Organisation',
    cell: ({ organisation_id, organisation_name }) =>
      organisation_id ? (
        <TextLink
          href={`/admin/organisations/${encodeURIComponent(organisation_id)}`}
          className="py-0.5 wrap-break-word whitespace-normal"
        >
          {organisation_name ?? 'View organisation'}
        </TextLink>
      ) : (
        <span className="text-muted-foreground">{organisation_name ?? 'None'}</span>
      ),
  },
  {
    id: 'time',
    header: 'When',
    cell: ({ created_at }) => <time dateTime={created_at}>{formatEventTime(created_at)}</time>,
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    isActions: true,
    cell: (event) => (
      <RowActions>
        <RowAction
          icon={<EyeIcon />}
          aria-label={`Details of ${actionLabel(event.action)}, ${formatEventTime(event.created_at)}`}
          onClick={() => onView?.(event)}
        >
          Details
        </RowAction>
      </RowActions>
    ),
    skeleton: <Skeleton className="h-9 w-24 rounded-full" />,
  },
];

export type AuditTableViewProps = {
  events: AuditEvent[] | undefined;
  isPending: boolean;
  /** Changes the wording of an empty list. */
  isFiltered: boolean;
  error?: { message: string } | null;
  onRetry: () => void;
  onClearFilters: () => void;
  onView: (event: AuditEvent) => void;
};

export function AuditTableView({ events, isFiltered, onView, onClearFilters, ...tableProps }: AuditTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Activity"
      stackWhenNarrow
      columns={getColumns(onView)}
      data={events}
      getRowId={(event) => event.id}
      emptyState={
        isFiltered ? (
          <EmptyState
            icon={<SearchXIcon />}
            title="No matches"
            description="Nothing was recorded for these filters."
            actions={
              <Button type="button" variant="outline" onClick={onClearFilters}>
                Clear filters
              </Button>
            }
          />
        ) : (
          <EmptyState
            icon={<HistoryIcon />}
            title="No activity yet"
            description="Changes appear here as they happen."
          />
        )
      }
    />
  );
}

/** The loading table on its own, for a Suspense fallback. */
export function AuditTableSkeleton() {
  return (
    <DataTable
      caption="Activity"
      stackWhenNarrow
      columns={getColumns()}
      data={undefined}
      getRowId={(event) => event.id}
      emptyState={null}
      isPending
    />
  );
}
