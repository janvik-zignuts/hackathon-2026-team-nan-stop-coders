import { ArrowRightLeftIcon, Settings2Icon, UsersIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';

import type { OrganisationMember, OrganisationModule } from '../types';

const getColumns = (moduleNames: ReadonlyMap<string, string>): DataTableColumn<OrganisationMember>[] => [
  {
    id: 'name',
    header: 'Member',
    isRowHeader: true,
    cell: ({ name, email, is_owner }) => (
      <span className="block wrap-break-word">
        {name} {is_owner && <Badge variant="sun">Owner</Badge>}
        <span className="block font-normal text-muted-foreground">{email}</span>
      </span>
    ),
  },
  {
    id: 'roles',
    header: 'Roles',
    cell: ({ roles, disabled_modules }) => (
      <span className="block whitespace-normal">
        {roles.map((role) => role.name).join(', ') || 'No role'}
        {disabled_modules.length > 0 && (
          <span className="block text-muted-foreground">
            Switched off: {disabled_modules.map((code) => moduleNames.get(code) ?? code).join(', ')}
          </span>
        )}
      </span>
    ),
  },
  { id: 'joined', header: 'Joined', cell: (row) => formatDay(row.joined_at) },
  {
    id: 'status',
    header: 'Status',
    cell: ({ status }) =>
      status === 'active' ? <Badge variant="success">Active</Badge> : <Badge variant="secondary">Inactive</Badge>,
  },
];

export function MembersSection({
  members,
  modules,
  canTransfer,
  transferHint,
  onTransfer,
}: {
  members: readonly OrganisationMember[];
  modules: readonly OrganisationModule[];
  /** False while the status does not allow it: the button is then left out. */
  canTransfer: boolean;
  /** Why the button is disabled. */
  transferHint?: string;
  onTransfer: () => void;
}) {
  return (
    <section aria-labelledby="members-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="members-title">Members</h2>
        {canTransfer && (
          <Button
            type="button"
            variant="outline"
            disabled={!!transferHint}
            aria-describedby={transferHint ? 'transfer-hint' : undefined}
            onClick={onTransfer}
          >
            <ArrowRightLeftIcon aria-hidden />
            Transfer ownership
          </Button>
        )}
      </div>
      {canTransfer && transferHint && (
        <p id="transfer-hint" className="text-sm text-muted-foreground">
          {transferHint}
        </p>
      )}
      <DataTable
        caption="Members"
        stackWhenNarrow
        columns={getColumns(new Map(modules.map((module) => [module.code, module.name])))}
        data={members}
        getRowId={(member) => member.id}
        emptyState={
          <EmptyState icon={<UsersIcon />} title="No members yet" description="Nobody has joined this organisation." />
        }
      />
    </section>
  );
}

export function ModulesPanel({ modules, onChange }: { modules: readonly OrganisationModule[]; onChange: () => void }) {
  return (
    <Panel aria-labelledby="modules-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="modules-title">Modules</h2>
        <Button type="button" variant="outline" disabled={!modules.length} onClick={onChange}>
          <Settings2Icon aria-hidden />
          Change modules
        </Button>
      </div>
      {modules.length ? (
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {modules.map(({ code, name, is_core, is_enabled }) => (
            <li key={code} className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2">
              <span className="min-w-0 font-bold wrap-break-word">{name}</span>
              <Badge variant={is_enabled ? 'success' : 'secondary'}>
                {is_core ? 'Always on' : is_enabled ? 'On' : 'Off'}
              </Badge>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted-foreground">No modules to show.</p>
      )}
    </Panel>
  );
}
