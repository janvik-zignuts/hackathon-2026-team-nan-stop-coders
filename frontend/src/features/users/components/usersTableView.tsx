import { AsyncContent } from '@/components/asyncContent';
import { DataTable, NameCell, type DataTableColumn } from '@/components/dataTable';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import type { Member } from '../types';

export type UsersTableViewProps = {
  members: Member[] | undefined;
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** Omit to hide the actions. */
  actions?: {
    /** False for the owner and for yourself. */
    isAllowed: (member: Member) => boolean;
    onToggleStatus: (member: Member) => void;
    onRemove: (member: Member) => void;
    isBusy: boolean;
  };
};

const COLUMNS: DataTableColumn<Member>[] = [
  { key: 'name', header: 'Name', cell: ({ name, email }) => <NameCell name={name} detail={email} /> },
  { key: 'role', header: 'Role', cell: ({ roles }) => roles.map(({ name }) => name).join(', ') },
  {
    key: 'status',
    header: 'Status',
    cell: ({ status }) => (
      <Badge variant={status === 'active' ? 'success' : 'secondary'}>
        {status === 'active' ? 'Active' : 'Inactive'}
      </Badge>
    ),
  },
];

export function UsersTableView({ members, isRefreshing = false, error, onRetry, actions }: UsersTableViewProps) {
  const columns: DataTableColumn<Member>[] = actions
    ? [
        ...COLUMNS,
        {
          key: 'actions',
          header: 'Actions',
          hideHeader: true,
          cell: (member) =>
            actions.isAllowed(member) && (
              <span className="flex flex-wrap panel:justify-end">
                <Button
                  type="button"
                  variant="ghost"
                  className="px-3"
                  disabled={actions.isBusy}
                  onClick={() => actions.onToggleStatus(member)}
                >
                  {member.status === 'active' ? 'Deactivate' : 'Activate'}
                  <span className="sr-only"> {member.name}</span>
                </Button>
                <Button
                  type="button"
                  variant="ghost-destructive"
                  className="px-3"
                  onClick={() => actions.onRemove(member)}
                >
                  Remove
                  <span className="sr-only"> {member.name}</span>
                </Button>
              </span>
            ),
        },
      ]
    : COLUMNS;

  return (
    <AsyncContent data={members} error={error} onRetry={onRetry} loadingLabel="Loading your team…">
      {(rows) =>
        rows.length ? (
          <DataTable
            label="Your team"
            columns={columns}
            rows={rows}
            getKey={({ id }) => id}
            isRefreshing={isRefreshing}
          />
        ) : (
          <p>No one here yet.</p>
        )
      }
    </AsyncContent>
  );
}
