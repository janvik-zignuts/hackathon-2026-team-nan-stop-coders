'use client';

import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { Chip } from '@/components/chip';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { SelectField } from '@/components/selectField';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { DEFAULT_ROWS, getPageCount } from '@/lib/pagination';

import { useAuditEvents } from '../api/hooks/useAuditEvents';
import { useOrganisationOptions } from '../api/hooks/useOrganisationOptions';
import { ACTION_AREAS, actionLabel, actorLabel, entityLabel } from '../labels';
import { auditSearchParams } from '../searchParams';
import type { AuditEvent } from '../types';
import { AuditEventDetails } from './auditEventDetails';
import { AuditHeader } from './auditHeader';
import { AuditTableView } from './auditTableView';

const ALL = 'all';

type Filters = {
  organisation_id?: string | null;
  action?: string | null;
  actor_id?: string | null;
  entity_id?: string | null;
};

export function AuditSection() {
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination(DEFAULT_ROWS);
  const [{ organisation_id: organisationId, action, actor_id: actorId, entity_id: entityId }, setFilters] =
    useQueryStates(auditSearchParams);
  const { data, error, isPending, isPlaceholderData, refetch } = useAuditEvents({
    page,
    page_size: pageSize,
    organisation_id: organisationId,
    action: action?.slice(0, 200) ?? null,
    actor_id: actorId,
    entity_id: entityId,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  const organisations = useOrganisationOptions().data?.items ?? [];
  const [selected, setSelected] = useState<AuditEvent | null>(null);

  const changeFilters = (patch: Filters) => {
    void setFilters(patch);
    resetPage();
  };

  const showOnly = (patch: Filters) => {
    setSelected(null);
    changeFilters(patch);
  };

  // An action typed into the address is listed too, so the field is never blank.
  const areas: string[] = [...ACTION_AREAS];
  if (action && !areas.includes(action)) areas.unshift(action);

  // Two organisations may share a name, so those also show the owner's email.
  const organisationOptions = organisations
    .map(({ id, name, owner }) => {
      const isShared = organisations.some((other) => other.id !== id && other.name === name);
      return { value: id, label: isShared && owner ? `${name} (${owner.email})` : name };
    })
    .sort((a, b) => a.label.localeCompare(b.label));

  // Names come with the rows. With no rows the filter still shows and can be cleared.
  const rows = isPlaceholderData ? undefined : data?.items;
  // One from the address that is not listed still needs a name, so the field is never blank.
  if (organisationId && !organisationOptions.some(({ value }) => value === organisationId)) {
    const name = rows?.find((event) => event.organisation_id === organisationId)?.organisation_name;
    organisationOptions.unshift({ value: organisationId, label: name ?? 'Selected organisation' });
  }
  const actorName = actorId ? rows?.[0]?.actor_name : undefined;
  const recordType = entityId ? rows?.[0]?.entity_type : undefined;

  const chips = [
    actorId && {
      key: 'actor_id',
      text: `Made by: ${actorName ? actorLabel(actorName) : 'one account'}`,
      removeLabel: 'Clear the person filter',
    },
    entityId && {
      key: 'entity_id',
      text: `Record: ${recordType ? entityLabel(recordType) : 'selected'}`,
      removeLabel: 'Clear the record filter',
    },
  ].filter((chip) => !!chip);

  return (
    <>
      <AuditHeader />

      <div className="flex flex-col gap-4">
        <div role="search" className="flex flex-wrap items-end gap-4">
          <SelectField
            label="Action"
            options={[
              { value: ALL, label: 'All actions' },
              ...areas.map((value) => ({ value, label: actionLabel(value) })),
            ]}
            value={action ?? ALL}
            onValueChange={(value) => changeFilters({ action: value === ALL ? null : value })}
            containerClassName="sm:w-64"
          />
          <SelectField
            label="Organisation"
            options={[{ value: ALL, label: 'All organisations' }, ...organisationOptions]}
            value={organisationId ?? ALL}
            onValueChange={(value) => changeFilters({ organisation_id: value === ALL ? null : value })}
            containerClassName="sm:w-72"
          />
          {chips.map(({ key, text, removeLabel }) => (
            <Chip key={key} removeLabel={removeLabel} onRemove={() => changeFilters({ [key]: null })}>
              <span className="min-w-0 wrap-break-word">{text}</span>
            </Chip>
          ))}
        </div>

        <AuditTableView
          events={data?.items}
          isPending={isPending || isPlaceholderData}
          isFiltered={!!action || !!organisationId || chips.length > 0}
          error={error}
          onRetry={() => void refetch()}
          onClearFilters={() => changeFilters({ organisation_id: null, action: null, actor_id: null, entity_id: null })}
          onView={setSelected}
        />

        <PageControls
          page={page}
          pageCount={data ? getPageCount(data.total, pageSize) : 1}
          onPageChange={setPage}
          total={data?.total}
          pageSize={pageSize}
          onPageSizeChange={setPageSize}
        />
      </div>

      <Modal
        open={!!selected}
        onOpenChange={(open) => !open && setSelected(null)}
        title={selected ? actionLabel(selected.action) : 'Details'}
        size="lg"
      >
        {selected && (
          <AuditEventDetails
            event={selected}
            onShowRecord={() => showOnly({ entity_id: selected.entity_id })}
            onShowOrganisation={(id) => showOnly({ organisation_id: id })}
          />
        )}
      </Modal>
    </>
  );
}
