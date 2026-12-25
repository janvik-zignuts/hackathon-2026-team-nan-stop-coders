'use client';

import { SearchXIcon } from 'lucide-react';
import Link from 'next/link';
import { useQueryStates } from 'nuqs';

import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { PageHeader } from '@/components/pageHeader';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { STAGES, stageDisplay } from '@/lib/candidateStage';
import { useDebouncedValue } from '@/lib/hooks/useDebouncedValue';
import { getPageCount } from '@/lib/pagination';
import { plural } from '@/lib/plural';
import { Can } from '@/lib/rbac/can';

import { useCandidates } from '../api/hooks/useCandidates';
import { candidateListSearchParams } from '../searchParams';
import { CandidateTable } from './candidateTable';

const FILTERS = [
  { value: 'all', label: 'All' },
  ...STAGES.map((stage) => ({ value: stage, label: stageDisplay[stage].label })),
] as const;

export function CandidateListSection() {
  const [{ q, stage, job, page, page_size }, setParams] = useQueryStates(candidateListSearchParams);
  const search = useDebouncedValue(q.trim());
  const candidates = useCandidates({
    search,
    stage: stage === 'all' ? undefined : stage,
    job_id: job,
    page,
    page_size,
  });
  const { data } = candidates;
  const isFiltered = stage !== 'all' || !!search || !!job || page > 1;

  return (
    <>
      <PageHeader
        title="Candidates"
        description="Everyone who applied or was added, in every campaign."
        actions={
          <Can anyPermission={['campaigns.read', 'candidates.review']}>
            <Button variant="outline" nativeButton={false} render={<Link href="/campaigns" />}>
              Add people in a campaign
            </Button>
          </Can>
        }
      />
      <TextInput
        type="search"
        label="Search by name or email"
        autoComplete="off"
        value={q}
        maxLength={200}
        containerClassName="max-w-md"
        onValueChange={(next) => void setParams({ q: next, page: 1 }, { history: 'replace' })}
      />
      <FilterPills
        label="Filter by stage"
        options={FILTERS}
        value={stage}
        onValueChange={(next) => void setParams({ stage: next, page: 1 }, { history: 'replace' })}
      />
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <p role="status" className="text-muted-foreground">
          {data && `${plural(data.total, 'candidate')}${job ? ' for one position' : ''}`}
        </p>
        {job && (
          <Button type="button" variant="outline" size="sm" onClick={() => void setParams({ job: null, page: 1 })}>
            Show all positions
          </Button>
        )}
      </div>
      <CandidateTable
        items={data?.items}
        isPending={candidates.isPending}
        isRefreshing={candidates.isPlaceholderData}
        error={data ? null : candidates.error}
        onRetry={() => void candidates.refetch()}
        emptyState={
          <EmptyState
            icon={isFiltered ? <SearchXIcon /> : undefined}
            title={isFiltered ? 'No candidates match' : 'No candidates yet'}
            description={isFiltered ? undefined : 'They show up here when someone applies or is added to a campaign.'}
            actions={
              isFiltered && (
                <Button type="button" variant="outline" onClick={() => void setParams(null)}>
                  Show everyone
                </Button>
              )
            }
          />
        }
      />
      <PageControls
        page={page}
        pageCount={getPageCount(data?.total ?? 0, page_size)}
        onPageChange={(next) => void setParams((current) => ({ page: next(current.page) }))}
      />
    </>
  );
}
