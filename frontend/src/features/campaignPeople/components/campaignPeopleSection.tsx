'use client';

import { DownloadIcon, FileUpIcon, UploadIcon, UserPlusIcon } from 'lucide-react';
import { useState } from 'react';

import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { Button } from '@/components/ui/button';
import { toQuery } from '@/lib/api/toQuery';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { saveCsv } from '@/lib/importFile/saveCsv';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useExportResults } from '../api/hooks/useExportResults';
import { usePeopleBoard } from '../api/hooks/usePeopleBoard';
import { usePeopleList } from '../api/hooks/usePeopleList';
import { countPeople } from '../display';
import type { PeopleFilters } from '../searchParams';
import type { BulkAction, CampaignJobOption, CampaignPerson } from '../types';
import { usePeopleFilters } from '../usePeopleFilters';
import { AddPeopleList } from './addPeopleList';
import { AddPersonForm } from './addPersonForm';
import { BulkDecision } from './bulkDecision';
import { CampaignPeopleSkeleton } from './campaignPeopleSkeleton';
import { PeopleBoard } from './peopleBoard';
import { PeopleFilterBar } from './peopleFilterBar';
import { PeopleSelectionBar } from './peopleSelectionBar';
import { PeopleTable } from './peopleTable';
import { UploadResumes } from './uploadResumes';

const VIEWS = [
  { value: 'list', label: 'List' },
  { value: 'board', label: 'Board' },
] as const;

type Selection = { key: string; people: ReadonlyMap<string, CampaignPerson> };
const NOBODY: ReadonlyMap<string, CampaignPerson> = new Map();

type OpenDialog = 'person' | 'list' | 'resumes';

const DIALOG_TEXT: Record<OpenDialog, { title: string; description: string }> = {
  person: {
    title: 'Add a person',
    description: 'They get an email with their personal link as soon as you add them.',
  },
  list: {
    title: 'Add people from a list',
    description: 'Upload a CSV or Excel file. You check everyone before anybody is added.',
  },
  resumes: {
    title: 'Upload resumes',
    description: 'For people who are already in this campaign. Name each file after the person’s email.',
  },
};

/** Only 2 to 4 people of one position can be compared. */
function getCompareHref(campaignId: string, people: readonly CampaignPerson[]): string | undefined {
  const jobId = people[0]?.job.job_id;
  if (people.length < 2 || people.length > 4 || people.some(({ job }) => job.job_id !== jobId)) return undefined;
  return `/compare${toQuery({ campaign: campaignId, job_id: jobId, ids: people.map(({ id }) => id).join(',') })}`;
}

type CampaignPeopleSectionProps = {
  campaignId: string;
  jobs: CampaignJobOption[];
  /** The campaign still takes people and changes. Without it, people can only be put on hold or rejected. */
  canChange: boolean;
};

export function CampaignPeopleSection({ campaignId, jobs, canChange }: CampaignPeopleSectionProps) {
  const { can, isPending: isAccessPending } = usePermissions();
  const canReadAll = can('candidates.read');
  const canOpen = canReadAll || can('candidates.review');
  const canAdd = canChange && can('candidates.create');
  const canDecide = can('reports.decide');

  const { filters, setFilters, clear } = usePeopleFilters();
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination();
  // Interviewers may open only the list.
  const isBoard = canReadAll && filters.view === 'board';
  const search = filters.search.trim().slice(0, 200);

  const [resumesSavedAt, setResumesSavedAt] = useState<number | null>(null);
  const list = usePeopleList(
    campaignId,
    {
      search,
      stage: filters.stage,
      on_hold: filters.on_hold,
      rule_result: filters.rule_result,
      job_id: filters.job_id,
      source: filters.source,
      candidate_type: filters.candidate_type,
      candidate_source: filters.candidate_source,
      needs_action: filters.needs_action,
      include_withdrawn: filters.include_withdrawn,
      sort: canReadAll ? filters.sort : 'newest',
      page,
      page_size: pageSize,
    },
    resumesSavedAt,
    canOpen && !isBoard,
  );
  const board = usePeopleBoard(campaignId, { search, job_id: filters.job_id }, resumesSavedAt, canOpen && isBoard);
  useClampPage(isBoard || list.isPlaceholderData ? undefined : list.data?.total);

  // Belongs to one set of filters: a decision must never include people chosen before the filters changed.
  const selectionKey = JSON.stringify({ ...filters, sort: null });
  const [selection, setSelection] = useState<Selection>({ key: selectionKey, people: NOBODY });
  const selected = selection.key === selectionKey ? selection.people : NOBODY;
  const choose = (people: readonly CampaignPerson[], isChosen: boolean) => {
    const next = new Map(selected);
    for (const person of people) {
      if (isChosen) next.set(person.id, person);
      else next.delete(person.id);
    }
    setSelection({ key: selectionKey, people: next });
  };

  const [dialog, setDialog] = useState<OpenDialog | null>(null);
  const [decision, setDecision] = useState<{ action: BulkAction; people: CampaignPerson[] } | null>(null);
  const exportResults = useExportResults(campaignId);

  if (isAccessPending) return <CampaignPeopleSkeleton />;
  if (!canOpen) {
    return (
      <EmptyState
        title="You cannot see the people of this campaign"
        description="Ask the owner of your organisation for access to candidates."
      />
    );
  }

  const changeFilters = (patch: Partial<PeopleFilters>) => {
    setFilters(patch);
    resetPage();
  };
  const clearFilters = () => {
    clear();
    resetPage();
  };

  const saveExport = () =>
    exportResults.mutate(undefined, {
      onSuccess: ({ filename, content, rows, truncated }) => {
        saveCsv(filename, content);
        if (truncated) notify.warning(`The file has only the newest ${countPeople(rows)} of this campaign.`);
        else notify.success(`${countPeople(rows)} saved in ${filename}.`);
      },
      onError: (error) => notify.danger(error.message),
    });

  const isFilteredOnBoard = !!search || !!filters.job_id;
  const isFiltered =
    isFilteredOnBoard ||
    !!filters.stage ||
    !!filters.rule_result ||
    !!filters.source ||
    !!filters.candidate_type ||
    !!filters.candidate_source ||
    filters.on_hold !== null ||
    filters.needs_action !== null ||
    filters.include_withdrawn;

  const total = isBoard ? board.data?.columns.reduce((sum, column) => sum + column.total, 0) : list.data?.total;

  const addButton = canAdd && (
    <Button type="button" onClick={() => setDialog('person')}>
      <UserPlusIcon aria-hidden />
      Add a person
    </Button>
  );
  const emptyState = (
    <EmptyState
      title="Nobody is in this campaign yet"
      description="People who apply with the campaign link show up here. Your team can add people too."
      actions={addButton}
    />
  );

  return (
    <section aria-label="People in this campaign" className="flex min-w-0 flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {canReadAll && (
          <FilterPills
            label="How to show people"
            options={VIEWS}
            value={isBoard ? 'board' : 'list'}
            onValueChange={(view) => changeFilters({ view })}
          />
        )}
        <div className="flex flex-wrap gap-2">
          {canReadAll && (
            <Button
              type="button"
              variant="outline"
              disabled={exportResults.isPending}
              aria-busy={exportResults.isPending}
              onClick={saveExport}
            >
              <DownloadIcon aria-hidden />
              {exportResults.isPending ? 'Preparing the file…' : 'Export everyone'}
            </Button>
          )}
          {canAdd && (
            <>
              <Button type="button" variant="outline" aria-haspopup="dialog" onClick={() => setDialog('resumes')}>
                <FileUpIcon aria-hidden />
                Upload resumes
              </Button>
              <Button type="button" variant="outline" aria-haspopup="dialog" onClick={() => setDialog('list')}>
                <UploadIcon aria-hidden />
                Add a list
              </Button>
              {addButton}
            </>
          )}
        </div>
      </div>

      <PeopleFilterBar
        filters={filters}
        jobs={jobs}
        isBoard={isBoard}
        canSortByScore={canReadAll}
        isFiltered={isBoard ? isFilteredOnBoard : isFiltered}
        onChange={changeFilters}
        onClear={clearFilters}
      />

      <p role="status" className="text-muted-foreground empty:hidden">
        {total !== undefined && countPeople(total)}
      </p>

      {isBoard ? (
        <PeopleBoard
          columns={board.data?.columns}
          isRefreshing={board.isPlaceholderData}
          error={board.error}
          onRetry={() => void board.refetch()}
          isFiltered={isFilteredOnBoard}
          emptyState={emptyState}
          onClear={clearFilters}
        />
      ) : (
        <>
          <PeopleTable
            people={list.data?.items}
            isPending={list.isPending}
            isRefreshing={list.isPlaceholderData}
            error={list.error}
            onRetry={() => void list.refetch()}
            showsMatch={canReadAll}
            selected={canDecide || canReadAll ? selected : undefined}
            onChoose={choose}
            isFiltered={isFiltered}
            emptyState={emptyState}
            onClear={clearFilters}
          />
          <PageControls
            page={page}
            pageSize={pageSize}
            total={list.data?.total}
            onPageChange={setPage}
            onPageSizeChange={setPageSize}
          />
          {(canDecide || canReadAll) && selected.size > 0 && (
            <PeopleSelectionBar
              count={selected.size}
              canMove={canChange}
              onDecide={canDecide ? (action) => setDecision({ action, people: [...selected.values()] }) : undefined}
              compareHref={canReadAll ? getCompareHref(campaignId, [...selected.values()]) : undefined}
              onClear={() => setSelection({ key: selectionKey, people: NOBODY })}
            />
          )}
        </>
      )}

      <Modal
        open={!!dialog}
        onOpenChange={(open) => !open && setDialog(null)}
        title={dialog ? DIALOG_TEXT[dialog].title : ''}
        description={dialog ? DIALOG_TEXT[dialog].description : undefined}
        size="lg"
      >
        {dialog === 'person' && (
          <AddPersonForm
            campaignId={campaignId}
            jobs={jobs}
            onAdded={(name) => {
              notify.success(`${name} is added. An email with the personal link is on its way.`);
              setDialog(null);
            }}
          />
        )}
        {dialog === 'list' && <AddPeopleList campaignId={campaignId} jobs={jobs} />}
        {dialog === 'resumes' && (
          <UploadResumes campaignId={campaignId} onSaved={() => setResumesSavedAt(Date.now())} />
        )}
      </Modal>

      <BulkDecision
        campaignId={campaignId}
        request={decision}
        onClose={() => setDecision(null)}
        onHandled={(people) => choose(people, false)}
      />
    </section>
  );
}
