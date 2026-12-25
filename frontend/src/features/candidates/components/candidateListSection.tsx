'use client';

import { CircleCheckIcon, PlusIcon, UploadIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { useDebouncedValue } from '@/lib/hooks/useDebouncedValue';
import { Can } from '@/lib/rbac/can';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCandidates } from '../api/hooks/useCandidates';
import { useImportCandidates } from '../api/hooks/useImportCandidates';
import { useOpenJobs } from '../api/hooks/useOpenJobs';
import { countCandidates, focusOnMount } from '../display';
import type { ImportFile } from '../types';
import { useCandidateFilters } from '../useCandidateFilters';
import { CandidateListView } from './candidateListView';
import { ImportFileDialog } from './importFileDialog';
import { ImportReview } from './importReview';

export function CandidateListSection() {
  const { filters, setFilters, reset } = useCandidateFilters();
  const q = useDebouncedValue(filters.q);
  const candidates = useCandidates({ ...filters, q });
  const jobs = useOpenJobs();
  const importCandidates = useImportCandidates();
  const { canAccessModule } = usePermissions();

  const [isChoosingFile, setIsChoosingFile] = useState(false);
  const [importFile, setImportFile] = useState<ImportFile | null>(null);
  const [saved, setSaved] = useState<{ count: number; leftOut: number } | null>(null);
  const [wasCancelled, setWasCancelled] = useState(false);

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
              setWasCancelled(true);
            }}
            onSave={(rows, leftOut) =>
              importCandidates.mutate(rows, {
                onSuccess: ({ savedCount }) => {
                  setSaved({ count: savedCount, leftOut });
                  setImportFile(null);
                  void reset();
                },
                onError: (error) => toast.error(error.message),
              })
            }
          />
        )}
      </AsyncContent>
    );
  }

  const { data } = candidates;
  return (
    <>
      <PageHeader
        title="Candidates"
        description={
          data &&
          `${data.total} people across ${data.openJobCount} open ${data.openJobCount === 1 ? 'position' : 'positions'}.`
        }
        actions={
          <Can permissions={['candidates.create']}>
            <Button
              type="button"
              variant="outline"
              aria-haspopup="dialog"
              // Focus comes back here from the review, which replaced this page.
              autoFocus={wasCancelled}
              onClick={() => {
                setSaved(null);
                setIsChoosingFile(true);
              }}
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

      {saved && (
        <Panel
          tone="mint"
          role="status"
          ref={focusOnMount}
          tabIndex={-1}
          className="flex-row flex-wrap items-center justify-between"
        >
          <div className="flex min-w-0 flex-[1_1_16.25rem] items-start gap-3">
            <CircleCheckIcon aria-hidden className="size-8 shrink-0 text-primary" />
            <div className="min-w-0">
              <h2>
                {countCandidates(saved.count)} {saved.count === 1 ? 'is' : 'are'} added
              </h2>
              <p>
                {saved.leftOut > 0 && `${saved.leftOut} ${saved.leftOut === 1 ? 'row was' : 'rows were'} left out. `}
                No invites are sent yet. Open a profile to send the interview link.
              </p>
            </div>
          </div>
          <Button type="button" variant="outline" onClick={() => setSaved(null)}>
            Close message
          </Button>
        </Panel>
      )}

      <AsyncContent
        data={data}
        error={candidates.error}
        onRetry={() => void candidates.refetch()}
        loadingLabel="Loading candidates…"
      >
        {(list) => (
          <CandidateListView
            list={list}
            isRefreshing={candidates.isPlaceholderData}
            filters={filters}
            onFiltersChange={(patch) => void setFilters(patch)}
            onReset={() => void reset()}
            canOpenReports={canAccessModule('reports')}
          />
        )}
      </AsyncContent>

      <ImportFileDialog
        open={isChoosingFile}
        onClose={() => setIsChoosingFile(false)}
        onRead={(file) => {
          setIsChoosingFile(false);
          setImportFile(file);
        }}
      />
    </>
  );
}
