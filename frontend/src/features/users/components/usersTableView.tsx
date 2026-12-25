import { Button } from '@/components/ui/button';
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';

import type { User } from '../types';

export type UsersTableViewProps = {
  users: User[] | undefined;
  isPending: boolean;
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** Omit to hide the action. */
  onEdit?: (user: User) => void;
  /** Omit to hide the action. */
  onDelete?: (user: User) => void;
};

export function UsersTableView({
  users,
  isPending,
  isRefreshing = false,
  error,
  onRetry,
  onEdit,
  onDelete,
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

  if (!users?.length) return <p>No users yet.</p>;

  const hasActions = !!onEdit || !!onDelete;

  return (
    <Table aria-busy={isRefreshing}>
      <TableCaption className="sr-only">Users</TableCaption>
      <TableHeader>
        <TableRow>
          <TableHead>Name</TableHead>
          <TableHead>Email</TableHead>
          {hasActions && <TableHead className="text-right">Actions</TableHead>}
        </TableRow>
      </TableHeader>
      <TableBody>
        {users.map((user) => (
          <TableRow key={user.id}>
            <TableCell>{user.name}</TableCell>
            <TableCell>{user.email}</TableCell>
            {hasActions && (
              <TableCell className="text-right">
                {onEdit && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => onEdit(user)}>
                    Edit
                  </Button>
                )}
                {onDelete && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => onDelete(user)}>
                    Delete
                  </Button>
                )}
              </TableCell>
            )}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
