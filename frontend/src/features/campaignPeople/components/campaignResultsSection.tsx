'use client';

import { SearchXIcon } from 'lucide-react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { LinearProgress } from '@/components/linearProgress';
import { Panel } from '@/components/panel';
import { SelectField } from '@/components/selectField';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { usePermissions } from '@/lib/rbac/usePermissions';
import { cn } from '@/lib/utils';

import { useCampaignResults } from '../api/hooks/useCampaignResults';
import { isDay } from '../searchParams';
import type { CampaignJobOption } from '../types';
import { useResultsFilters } from '../useResultsFilters';
import { CampaignResultsSkeleton, ResultsShapes } from './campaignResultsSkeleton';
import { CampaignResultsView } from './campaignResultsView';

const EVERY = 'every';

type CampaignResultsSectionProps = { campaignId: string; jobs: CampaignJobOption[] };

export function CampaignResultsSection({ campaignId, jobs }: CampaignResultsSectionProps) {
  const { can, isPending: isAccessPending } = usePermissions();
  const canRead = can('dashboard.read');
  const { filters, setFilters, clear } = useResultsFilters();
  const { from, to, job_id } = filters;
  // The API refuses it, so it is not asked.
  const isWrongOrder = !!from && !!to && from > to;
  const results = useCampaignResults(campaignId, { from, to, job_id }, canRead && !isWrongOrder);

  if (isAccessPending) return <CampaignResultsSkeleton />;
  if (!canRead) {
    return (
      <EmptyState
        title="You cannot see the results of this campaign"
        description="Ask the owner of your organisation for access to the dashboard."
      />
    );
  }

  const isFiltered = !!from || !!to || !!job_id;
  const setDay = (key: 'from' | 'to', value: string) => {
    if (!value || isDay(value)) setFilters({ [key]: value });
  };

  return (
    <section aria-label="Results of this campaign" className="flex min-w-0 flex-col gap-5">
      <Panel as="div" tone="muted" role="search" aria-label="Filter the results">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <SelectField
            label="Position"
            options={[
              { value: EVERY, label: 'Every position' },
              ...jobs.map(({ id, title }) => ({ value: id, label: title || 'Position without a name' })),
            ]}
            value={job_id || EVERY}
            placeholder="Every position"
            onValueChange={(id) => setFilters({ job_id: !id || id === EVERY ? '' : id })}
            containerClassName="sm:max-xl:col-span-2"
          />
          <TextInput
            label="Applied from"
            type="date"
            value={from}
            max={to || undefined}
            debounceMs={500}
            onValueChange={(value) => setDay('from', value)}
          />
          <TextInput
            label="Applied until"
            type="date"
            value={to}
            min={from || undefined}
            debounceMs={500}
            onValueChange={(value) => setDay('to', value)}
            error={isWrongOrder ? { message: 'Choose a day on or after the first one.' } : undefined}
          />
        </div>
        {isFiltered && (
          <Button type="button" variant="ghost" className="self-start" onClick={clear}>
            Clear filters
          </Button>
        )}
      </Panel>

      {!isWrongOrder && (
        <AsyncContent
          data={results.data}
          error={results.error}
          onRetry={() => void results.refetch()}
          loadingLabel="Loading the results…"
          skeleton={<ResultsShapes />}
        >
          {(data) => {
            if (!data.has_candidates) {
              return isFiltered ? (
                <EmptyState
                  icon={<SearchXIcon />}
                  title="Nobody matches"
                  description="Nobody applied for this position or in these days."
                  actions={
                    <Button type="button" variant="outline" onClick={clear}>
                      Clear filters
                    </Button>
                  }
                />
              ) : (
                <EmptyState
                  title="No results yet"
                  description="They show up as soon as the first person applies. Share the campaign link, or add people yourself."
                />
              );
            }
            return (
              <div className="relative">
                {results.isPlaceholderData && <LinearProgress label="Updating the results…" />}
                <div className={cn('transition-opacity', results.isPlaceholderData && 'opacity-60')}>
                  <CampaignResultsView results={data} />
                </div>
              </div>
            );
          }}
        </AsyncContent>
      )}
    </section>
  );
}
