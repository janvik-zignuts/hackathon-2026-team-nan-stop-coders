'use client';

import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { useAuth } from '@/lib/auth/useAuth';

/** Lists what the signed-in user may do, module by module. */
export function AccessSummary() {
  const { session } = useAuth();
  if (!session) return null;

  const rows = session.modules.map(({ code, name }) => ({
    code,
    name,
    actions: session.permissions
      .filter((permission) => permission.startsWith(`${code}.`))
      .map((permission) => permission.slice(code.length + 1).replaceAll('_', ' ')),
  }));

  return (
    <section aria-labelledby="access-heading" className="space-y-3 rounded-xl border bg-card p-6">
      <h2 id="access-heading">Your access</h2>
      <Table>
        <TableCaption className="sr-only">Modules you can use and what you can do in each</TableCaption>
        <TableHeader>
          <TableRow>
            <TableHead>Module</TableHead>
            <TableHead>You can</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map(({ code, name, actions }) => (
            <TableRow key={code}>
              <TableCell>{name}</TableCell>
              <TableCell className="whitespace-normal">{actions.join(', ')}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </section>
  );
}
