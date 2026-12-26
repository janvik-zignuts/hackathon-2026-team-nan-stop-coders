'use client';

import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { PageHeader } from '@/components/pageHeader';
import { SearchInput } from '@/components/searchInput';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { DEFAULT_ROWS } from '@/lib/pagination';

import { useReportPeople } from '../api/hooks/useReportPeople';
import { useReports } from '../api/hooks/useReports';
import { REPORT_LIST_SHOWS, type ReportListFilters } from '../searchParams';
import type { ReportPerson } from '../types';
import { useReportFilters } from '../useReportFilters';
import { ReportTable } from './reportTable';

const SHOW_LABELS: Record<ReportListFilters['show'], string> = {
  all: 'All',
  open: 'Not decided',
  decided: 'Decided',
};

const isShown = ({ is_closed }: ReportPerson, show: ReportListFilters['show']) =>
  show === 'all' || is_closed === (show === 'decided');

const matches = ({ name, email, job }: ReportPerson, search: string) =>
  [name, email, job.name].some((text) => text.toLowerCase().includes(search));

export function ReportListSection() {
  const { filters, setFilters, clear } = useReportFilters();
  // Each row needs a request of its own, so a page starts small.
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination(DEFAULT_ROWS);
  const people = useReportPeople();

  const search = filters.q.trim().toLowerCase();
  const found = people.data?.filter((person) => matches(person, search));
  const shown = found?.filter((person) => isShown(person, filters.show));
  const onPage = shown?.slice((page - 1) * pageSize, page * pageSize);
  useClampPage(shown?.length, DEFAULT_ROWS);
  const reports = useReports(onPage?.map(({ application_id }) => application_id) ?? []);

  return (
    <>
      <PageHeader title="Reports" description="AI writes a report after a candidate's last round. A person decides." />
      <section aria-label="Reports" className="flex flex-col gap-4">
        <SearchInput
          label="Search by name, email or position"
          placeholder="Search reports"
          value={filters.q}
          onValueChange={(q) => {
            setFilters({ q });
            resetPage();
          }}
        />
        <FilterPills
          label="Show"
          value={filters.show}
          onValueChange={(show) => {
            setFilters({ show });
            resetPage();
          }}
          options={REPORT_LIST_SHOWS.map((show) => ({
            value: show,
            label: found
              ? `${SHOW_LABELS[show]}, ${found.filter((person) => isShown(person, show)).length}`
              : SHOW_LABELS[show],
          }))}
        />
        <ReportTable
          rows={onPage?.map((person, index) => ({
            person,
            report: reports[index]?.data,
            hasFailed: !!reports[index]?.error,
          }))}
          isPending={people.isPending}
          // A later refresh that fails must not take the list away.
          error={people.data ? null : people.error}
          onRetry={() => void people.refetch()}
          isFiltered={!!search || filters.show !== 'all'}
          onClear={() => {
            clear();
            resetPage();
          }}
        />
      </section>
      <PageControls
        page={page}
        pageSize={pageSize}
        total={shown?.length}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
      />
    </>
  );
}
