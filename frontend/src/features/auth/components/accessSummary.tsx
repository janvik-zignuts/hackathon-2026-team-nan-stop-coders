'use client';

import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { useAuth } from '@/lib/auth/useAuth';
import { MODULES, type Module } from '@/lib/rbac/permissions';

const toLabel = (value: string) => value.charAt(0).toUpperCase() + value.slice(1).replaceAll('_', ' ');

/** Lists what the signed-in user may do, module by module. */
export function AccessSummary() {
  const { session } = useAuth();
  if (!session) return null;

  const rows = (Object.keys(MODULES) as Module[])
    .map((module) => ({
      module,
      actions: session.permissions
        .filter((permission) => permission.startsWith(`${module}:`))
        .map((permission) => permission.slice(module.length + 1)),
    }))
    .filter(({ actions }) => actions.length > 0);

  return (
    <section aria-labelledby="access-heading" className="space-y-3 rounded-xl border bg-card p-6">
      <h2 id="access-heading" className="text-lg font-semibold">
        Your access
      </h2>
      <Table>
        <TableCaption className="sr-only">Modules you can use and what you can do in each</TableCaption>
        <TableHeader>
          <TableRow>
            <TableHead>Module</TableHead>
            <TableHead>You can</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map(({ module, actions }) => (
            <TableRow key={module}>
              <TableCell>{toLabel(module)}</TableCell>
              <TableCell className="whitespace-normal">{actions.join(', ')}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </section>
  );
}
