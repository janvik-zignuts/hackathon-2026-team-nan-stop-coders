import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';

import type { Member } from '../types';

export type UsersTableViewProps = {
  members: Member[] | undefined;
  isPending: boolean;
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

export function UsersTableView({
  members,
  isPending,
  isRefreshing = false,
  error,
  onRetry,
  actions,
}: UsersTableViewProps) {
  if (isPending) return <p role="status">Loading users…</p>;

  if (error) {
    return (
      <div role="alert">
        <p>{error.message}</p>
        {onRetry && (
          <Button type="button" variant="outline" onClick={onRetry}>
            Try again
          </Button>
        )}
      </div>
    );
  }

  if (!members?.length) return <p>No users yet.</p>;

  return (
    <Table aria-busy={isRefreshing}>
      <TableCaption className="sr-only">Users</TableCaption>
      <TableHeader>
        <TableRow>
          <TableHead>Name</TableHead>
          <TableHead>Email</TableHead>
          <TableHead>Role</TableHead>
          <TableHead>Status</TableHead>
          {actions && <TableHead className="text-right">Actions</TableHead>}
        </TableRow>
      </TableHeader>
      <TableBody>
        {members.map((member) => (
          <TableRow key={member.id}>
            <TableCell>{member.name}</TableCell>
            <TableCell>{member.email}</TableCell>
            <TableCell>{member.roles.map(({ name }) => name).join(', ')}</TableCell>
            <TableCell>
              <Badge variant={member.status === 'active' ? 'success' : 'secondary'}>
                {member.status === 'active' ? 'Active' : 'Inactive'}
              </Badge>
            </TableCell>
            {actions && (
              <TableCell className="text-right">
                {actions.isAllowed(member) && (
                  <>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={actions.isBusy}
                      onClick={() => actions.onToggleStatus(member)}
                    >
                      {member.status === 'active' ? 'Deactivate' : 'Activate'}
                    </Button>
                    <Button type="button" variant="ghost" size="sm" onClick={() => actions.onRemove(member)}>
                      Remove
                    </Button>
                  </>
                )}
              </TableCell>
            )}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
