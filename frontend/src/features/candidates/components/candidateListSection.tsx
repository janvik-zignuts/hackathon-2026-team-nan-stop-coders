'use client';

import { PlusIcon, UploadIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { PageControls } from '@/components/pageControls';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';

import { useCandidates } from '../api/hooks/useCandidates';
import { useImportCandidates } from '../api/hooks/useImportCandidates';
import { useJobSkills } from '../api/hooks/useJobSkills';
import { useOpenJobs } from '../api/hooks/useOpenJobs';
import { countCandidates } from '../display';
import type { ImportFile, ImportResult } from '../types';
import { useCandidateFilters } from '../useCandidateFilters';
import { CandidateListView } from './candidateListView';
import { ImportFileDialog } from './importFileDialog';
import { ImportReview } from './importReview';

const MAX_REASONS = 3;

/** Says how many were added, and why the API refused rows that were ready when they were checked. */
function notifyImported({ added, skipped }: ImportResult, rowCount: number) {
  const leftOut = rowCount - added;
  const leftOutText = leftOut > 0 ? ` ${leftOut} ${leftOut === 1 ? 'row was' : 'rows were'} left out.` : '';
  const message = `${countCandidates(added)} ${added === 1 ? 'is' : 'are'} added.${leftOutText}`;
  if (added) notify.success(message);
  else notify.warning(message);

  if (!skipped.length) return;
  const reasons = skipped
    .slice(0, MAX_REASONS)
    .map(({ name, email, problems }) => `${name || email}: ${problems.join(', ')}`);
  const more = skipped.length - reasons.length;
  notify.warning(`Not added. ${reasons.join('. ')}.${more > 0 ? ` And ${more} more.` : ''}`);
}

export function CandidateListSection() {
  const { filters, setFilters, reset } = useCandidateFilters();
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination();
  // The search field only commits its value after it stops changing, so this needs no debounce of its own.
  const candidates = useCandidates({
    search: filters.q.trim().slice(0, 200),
    stage: filters.stage === 'all' ? undefined : filters.stage,
    // Without this the API leaves out everyone who is shortlisted or rejected.
    include_closed: filters.closed || filters.stage === 'selected' || filters.stage === 'rejected',
    job_id: filters.job_id || undefined,
    type: filters.type === 'all' ? undefined : filters.type,
    sort: filters.sort,
    page,
    page_size: pageSize,
  });
  useClampPage(candidates.isPlaceholderData ? undefined : candidates.data?.total);
  const jobs = useOpenJobs();
  // The chosen position may be a draft or closed, and then it is not in the list of open ones.
  const isOtherJob = !!filters.job_id && !jobs.data?.some(({ id }) => id === filters.job_id);
  const otherJob = useJobSkills(isOtherJob && jobs.isFetched ? filters.job_id : '');
  const positions = (jobs.data ?? []).map(({ id, title }) => ({ value: id, label: title }));
  if (isOtherJob) positions.unshift({ value: filters.job_id, label: otherJob.data?.title ?? 'Chosen position' });
  const importCandidates = useImportCandidates();

  const [isChoosingFile, setIsChoosingFile] = useState(false);
  const [importFile, setImportFile] = useState<ImportFile | null>(null);
  const [hasReviewed, setHasReviewed] = useState(false);

  if (importFile) {
    return (
      <AsyncContent data={jobs.data} error={jobs.error} onRetry={() => void jobs.refetch()}>
        {(openJobs) => (
          <ImportReview
            file={importFile}
            jobs={openJobs}
            isSaving={importCandidates.isPending}
            onCancel={() => {
              setImportFile(null);
              setHasReviewed(true);
            }}
            onSave={(rows) =>
              importCandidates.mutate(rows, {
                onSuccess: (result) => {
                  notifyImported(result, importFile.rows.length);
                  setImportFile(null);
                  setHasReviewed(true);
                  void reset();
                  resetPage();
                },
                onError: (error) => notify.danger(error.message),
              })
            }
          />
        )}
      </AsyncContent>
    );
  }

  return (
    <>
      <PageHeader
        title="Candidates"
        description={
          candidates.data && `${candidates.data.total} ${candidates.data.total === 1 ? 'candidate' : 'candidates'}.`
        }
        actions={
          <Can permissions={['candidates.create']}>
            <Button
              type="button"
              variant="outline"
              aria-haspopup="dialog"
              // Focus comes back here from the review, which replaced this page.
              autoFocus={hasReviewed}
              onClick={() => setIsChoosingFile(true)}
            >
              <UploadIcon aria-hidden />
              Import CSV or Excel
            </Button>
            <Button nativeButton={false} render={<Link href="/candidates/new" />}>
              <PlusIcon aria-hidden />
              Add a candidate
            </Button>
          </Can>
        }
      />

      <CandidateListView
        candidates={candidates.data?.items}
        total={candidates.data?.total}
        isPending={candidates.isPending}
        isRefreshing={candidates.isPlaceholderData}
        error={candidates.error}
        onRetry={() => void candidates.refetch()}
        filters={filters}
        positions={positions}
        onFiltersChange={(patch) => {
          void setFilters(patch);
          resetPage();
        }}
        onReset={() => {
          void reset();
          resetPage();
        }}
      />

      <PageControls
        page={page}
        pageSize={pageSize}
        total={candidates.data?.total}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
      />

      <ImportFileDialog
        open={isChoosingFile}
        // An empty list would say that no position is open, so an error counts as unknown.
        jobs={jobs.data}
        onClose={() => setIsChoosingFile(false)}
        onRead={(file) => {
          setIsChoosingFile(false);
          setImportFile(file);
        }}
      />
    </>
  );
}
