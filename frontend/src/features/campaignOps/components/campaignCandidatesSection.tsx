'use client';

import { DownloadIcon, SearchXIcon, UploadIcon, UserPlusIcon } from 'lucide-react';
import Link from 'next/link';
import { useQueryStates } from 'nuqs';
import { useId, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { FilterPopover } from '@/components/filterPopover';
import { FreshOnReturn } from '@/components/freshOnReturn';
import { PageControls } from '@/components/pageControls';
import { SearchInput } from '@/components/searchInput';
import { SelectField } from '@/components/selectField';
import { Button } from '@/components/ui/button';
import { CANDIDATE_SOURCES, sourceLabels, stageDisplay, STAGES } from '@/lib/candidateStage';
import { downloadCsv } from '@/lib/downloadText';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useApplications } from '../api/hooks/useApplications';
import { useExportCandidates } from '../api/hooks/useExportCandidates';
import { errorText } from '../display';
import { candidateListSearchParams } from '../searchParams';
import { type ApplicationItem, type BulkAction, type Campaign } from '../types';
import { AddCandidateForm } from './addCandidateForm';
import { ApplicationList } from './applicationList';
import { BulkDecisionDialog } from './bulkDecisionDialog';
import { CandidateBoard } from './candidateBoard';

const STAGE_OPTIONS = [
  { value: 'all', label: 'All' },
  ...STAGES.map((stage) => ({ value: stage, label: stageDisplay[stage].label })),
] as const;
const SOURCE_OPTIONS = [
  { value: 'all', label: 'Every source' },
  ...CANDIDATE_SOURCES.map((source) => ({ value: source, label: sourceLabels[source] })),
] as const;
const TYPE_OPTIONS = [
  { value: 'all', label: 'Every type' },
  { value: 'NORMAL', label: 'Normal' },
  { value: 'CAMPAIGN', label: 'Campaign' },
] as const;

const VIEW_OPTIONS = [
  { value: 'list', label: 'List' },
  { value: 'board', label: 'Board' },
] as const;
const SORT_OPTIONS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'score', label: 'Highest score first' },
] as const;
const BULK_ACTIONS = [
  { value: 'move_forward', label: 'Move forward' },
  { value: 'hold', label: 'Put on hold' },
  { value: 'reject', label: 'Reject' },
] as const satisfies { value: BulkAction; label: string }[];
/** The server's limit for one decision about several people. */
const MAX_CHOSEN = 200;

export function CampaignCandidatesSection({ campaign }: { campaign: Campaign }) {
  const id = useId();
  const { can } = usePermissions();
  const [{ q, job, stage, source, type, sort, todo, view, page, page_size }, setParams] =
    useQueryStates(candidateListSearchParams);
  const [isAdding, setIsAdding] = useState(false);
  const search = q.trim();
  const chosen = (value: string) => (value === 'all' ? undefined : value);
  // Interviewers cannot open the board, so the address alone does not show it to them.
  const isBoard = view === 'board' && can('candidates.read');
  const applications = useApplications(campaign.id, {
    search,
    sort,
    needs_action: todo || undefined,
    job_id: chosen(job),
    stage: chosen(stage),
    source: chosen(source),
    candidate_type: chosen(type),
    page,
    page_size,
  });
  useClampPage(applications.isPlaceholderData ? undefined : applications.data?.total);

  /** Name by application ID. Kept while turning pages, and emptied by a new filter. */
  const [people, setPeople] = useState<ReadonlyMap<string, string>>(new Map());
  const [bulkAction, setBulkAction] = useState<BulkAction | null>(null);
  const canDecide = can('reports.decide');
  const canBeChosen = ({ stage: at, withdrawn }: ApplicationItem) =>
    at !== 'selected' && at !== 'rejected' && !withdrawn;
  const toggle = (items: readonly ApplicationItem[], isOn: boolean) => {
    const next = new Map(people);
    for (const item of items) {
      if (isOn) next.set(item.id, item.name);
      else next.delete(item.id);
    }
    if (next.size > MAX_CHOSEN) return notify.warning(`Choose up to ${MAX_CHOSEN} people at a time.`);
    setPeople(next);
  };

  // A new filter starts at the first page.
  const filter = (patch: Parameters<typeof setParams>[0]) => {
    setPeople(new Map());
    void setParams({ ...patch, page: 1 }, { history: 'replace' });
  };
  const reset = () => {
    setPeople(new Map());
    void setParams(null, { history: 'replace' });
  };
  const isFiltered = !!search || todo || [job, stage, source, type].some((value) => value !== 'all') || page > 1;

  // The board only filters by job, so the others do not count there.
  const activeCount = [
    job !== 'all',
    !isBoard && stage !== 'all',
    !isBoard && source !== 'all',
    !isBoard && type !== 'all',
    !isBoard && sort !== 'newest',
    !isBoard && todo,
  ].filter(Boolean).length;

  const exporting = useExportCandidates();
  const exportAll = () =>
    exporting.mutate(campaign.id, {
      onSuccess: ({ filename, content, rows, truncated }) => {
        downloadCsv(filename, content);
        if (truncated) notify.warning(`The file has only the newest ${rows.toLocaleString('en')} people.`);
      },
      onError: (error) => notify.danger(errorText(error)),
    });
  const isPastDeadline = !!campaign.closes_on && campaign.closes_on < new Date().toLocaleDateString('en-CA');

  return (
    <section aria-labelledby={`${id}-title`} className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id={`${id}-title`}>Candidates</h2>
        <div className="flex flex-wrap gap-3">
          <Can permissions={['candidates.create']}>
            {campaign.status === 'published' && !isPastDeadline && (
              <Button type="button" variant="outline" aria-expanded={isAdding} onClick={() => setIsAdding(!isAdding)}>
                <UserPlusIcon aria-hidden />
                Add to this campaign
              </Button>
            )}
            <Button variant="outline" nativeButton={false} render={<Link href={`/campaigns/${campaign.id}/upload`} />}>
              <UploadIcon aria-hidden />
              Upload a list or resumes
            </Button>
          </Can>
          <Can permissions={['candidates.read']}>
            <Button type="button" variant="outline" disabled={exporting.isPending} onClick={exportAll}>
              <DownloadIcon aria-hidden />
              {exporting.isPending ? 'Preparing the file…' : 'Download all as CSV'}
            </Button>
          </Can>
        </div>
      </div>
      {isAdding && (
        <FreshOnReturn>
          <AddCandidateForm campaign={campaign} onDone={() => setIsAdding(false)} />
        </FreshOnReturn>
      )}

      <Can permissions={['candidates.read']}>
        <FilterPills
          label="View"
          options={VIEW_OPTIONS}
          value={view}
          onValueChange={(next) => filter({ view: next })}
        />
      </Can>

      <div role="search" className="flex items-end gap-3">
        <SearchInput
          label="Search by name or email"
          placeholder="Search candidates"
          value={q}
          onValueChange={(next) => filter({ q: next })}
          containerClassName="flex-1"
        />
        <FilterPopover
          activeCount={activeCount}
          onClear={() => filter({ job: 'all', stage: 'all', source: 'all', type: 'all', sort: 'newest', todo: false })}
          toggle={
            !isBoard && (
              <label className="flex min-h-11 items-center gap-3 font-bold">
                <input
                  type="checkbox"
                  className="size-6 shrink-0 accent-primary"
                  checked={todo}
                  onChange={(event) => filter({ todo: event.target.checked })}
                />
                Waiting for me
              </label>
            )
          }
        >
          {!isBoard && (
            <SelectField
              label="Status"
              value={stage}
              onValueChange={(next) => filter({ stage: next ?? 'all' })}
              options={STAGE_OPTIONS}
            />
          )}
          <SelectField
            label="Job"
            value={job}
            onValueChange={(next) => filter({ job: next ?? 'all' })}
            options={[
              { value: 'all', label: 'Every job' },
              ...campaign.jobs.map((item) => ({ value: item.job_id, label: item.title })),
            ]}
          />
          {!isBoard && (
            <>
              <SelectField
                label="Source"
                value={source}
                onValueChange={(next) => filter({ source: next ?? 'all' })}
                options={SOURCE_OPTIONS}
              />
              <SelectField
                label="Type"
                value={type}
                onValueChange={(next) => filter({ type: next ?? 'all' })}
                options={TYPE_OPTIONS}
              />
              <SelectField
                label="Order"
                value={sort}
                onValueChange={(next) => filter({ sort: next ?? 'newest' })}
                options={SORT_OPTIONS}
              />
            </>
          )}
        </FilterPopover>
      </div>
      {isBoard ? (
        <CandidateBoard campaignId={campaign.id} params={{ search, job_id: chosen(job) }} />
      ) : (
        <>
          {people.size > 0 && (
            <div className="flex flex-wrap items-center gap-3 rounded-xl bg-muted p-3">
              <strong role="status">{people.size} chosen</strong>
              {BULK_ACTIONS.map(({ value, label }) => (
                <Button key={value} type="button" size="sm" variant="outline" onClick={() => setBulkAction(value)}>
                  {label}
                </Button>
              ))}
              <Button type="button" size="sm" variant="ghost" onClick={() => setPeople(new Map())}>
                Clear
              </Button>
            </div>
          )}

          <AsyncContent
            data={applications.data}
            error={applications.error}
            onRetry={() => void applications.refetch()}
            loadingLabel="Loading candidates…"
          >
            {({ items, total }) =>
              items.length ? (
                <>
                  <p role="status" className="text-muted-foreground">
                    Showing {items.length} of {total}
                  </p>
                  {canDecide && items.some(canBeChosen) && (
                    <label className="flex min-h-11 items-center gap-3 self-start">
                      <input
                        type="checkbox"
                        className="size-6 accent-primary"
                        checked={items.filter(canBeChosen).every(({ id: itemId }) => people.has(itemId))}
                        onChange={(event) => toggle(items.filter(canBeChosen), event.target.checked)}
                      />
                      Choose everyone on this page who is not decided
                    </label>
                  )}
                  <div aria-busy={applications.isPlaceholderData} className="transition-opacity aria-busy:opacity-60">
                    <ApplicationList
                      campaignId={campaign.id}
                      items={items}
                      selection={
                        canDecide
                          ? {
                              has: (itemId) => people.has(itemId),
                              onToggle: (item) => toggle([item], !people.has(item.id)),
                              canChoose: canBeChosen,
                            }
                          : undefined
                      }
                    />
                  </div>
                  <PageControls
                    page={page}
                    pageSize={page_size}
                    total={total}
                    onPageChange={(next) => void setParams((current) => ({ page: next(current.page) }))}
                    onPageSizeChange={(size) => void setParams({ page_size: size, page: 1 }, { history: 'replace' })}
                  />
                </>
              ) : (
                <EmptyState
                  icon={<SearchXIcon />}
                  title={isFiltered ? 'No one matches' : 'No one has applied yet'}
                  description={isFiltered ? 'Try another word or filter.' : 'Share the campaign link to start.'}
                  actions={
                    isFiltered && (
                      <Button type="button" variant="outline" onClick={reset}>
                        Show everyone
                      </Button>
                    )
                  }
                />
              )
            }
          </AsyncContent>
        </>
      )}
      <BulkDecisionDialog
        campaignId={campaign.id}
        action={bulkAction}
        chosen={people}
        onClose={() => setBulkAction(null)}
        onDecided={(ids) => {
          const next = new Map(people);
          for (const decided of ids) next.delete(decided);
          setPeople(next);
        }}
      />
    </section>
  );
}
