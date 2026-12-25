'use client';

import { SearchXIcon, UserPlusIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useId, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { SelectField } from '@/components/selectField';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { useDebouncedValue } from '@/lib/hooks/useDebouncedValue';
import { getPageCount } from '@/lib/pagination';
import { Can } from '@/lib/rbac/can';

import { useApplications } from '../api/hooks/useApplications';
import { sourceLabels, stageDisplay } from '../display';
import { candidateListSearchParams } from '../searchParams';
import { CANDIDATE_SOURCES, STAGES, type Campaign } from '../types';
import { AddCandidateForm } from './addCandidateForm';
import { ApplicationList } from './applicationList';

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

export function CampaignCandidatesSection({ campaign }: { campaign: Campaign }) {
  const id = useId();
  const [{ q, job, stage, source, type, page, page_size }, setParams] = useQueryStates(candidateListSearchParams);
  const [isAdding, setIsAdding] = useState(false);
  const search = useDebouncedValue(q.trim());
  const chosen = (value: string) => (value === 'all' ? undefined : value);
  const applications = useApplications(campaign.id, {
    search,
    job_id: chosen(job),
    stage: chosen(stage),
    source: chosen(source),
    candidate_type: chosen(type),
    page,
    page_size,
  });
  // A new filter starts at the first page.
  const filter = (patch: Parameters<typeof setParams>[0]) =>
    void setParams({ ...patch, page: 1 }, { history: 'replace' });
  const reset = () => void setParams(null, { history: 'replace' });
  const isFiltered = !!search || [job, stage, source, type].some((value) => value !== 'all') || page > 1;
  const isPastDeadline = !!campaign.closes_on && campaign.closes_on < new Date().toLocaleDateString('en-CA');

  return (
    <section aria-labelledby={`${id}-title`} className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id={`${id}-title`}>Candidates</h2>
        {campaign.status === 'published' && !isPastDeadline && (
          <Can permissions={['candidates.create']}>
            <Button type="button" variant="outline" aria-expanded={isAdding} onClick={() => setIsAdding(!isAdding)}>
              <UserPlusIcon aria-hidden />
              Add to this campaign
            </Button>
          </Can>
        )}
      </div>
      {isAdding && <AddCandidateForm campaign={campaign} onDone={() => setIsAdding(false)} />}

      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(13rem,100%),1fr))] items-start gap-4">
        <TextInput
          type="search"
          label="Search by name or email"
          autoComplete="off"
          value={q}
          onValueChange={(next) => filter({ q: next })}
        />
        <SelectField
          label="Job"
          value={job}
          onValueChange={(next) => filter({ job: next ?? 'all' })}
          options={[
            { value: 'all', label: 'Every job' },
            ...campaign.jobs.map((item) => ({ value: item.job_id, label: item.title })),
          ]}
        />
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
      </div>
      <FilterPills
        label="Filter by stage"
        options={STAGE_OPTIONS}
        value={stage}
        onValueChange={(next) => filter({ stage: next })}
      />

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
              <div aria-busy={applications.isPlaceholderData} className="transition-opacity aria-busy:opacity-60">
                <ApplicationList campaignId={campaign.id} items={items} />
              </div>
              <PageControls
                page={page}
                pageCount={getPageCount(total, page_size)}
                onPageChange={(next) => void setParams((current) => ({ page: next(current.page) }))}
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
    </section>
  );
}
