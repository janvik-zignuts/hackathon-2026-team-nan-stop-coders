'use client';

import { AnalyticsFilterBar } from '@/components/analyticsFilterBar';
import { AsyncContent } from '@/components/asyncContent';
import { useAnalyticsFilters } from '@/lib/hooks/useAnalyticsFilters';
import { cn } from '@/lib/utils';

import { useCampaignResults } from '../api/hooks/useCampaignResults';
import type { Campaign } from '../types';
import { CampaignResultsView } from './campaignResultsView';

/** How far people got and how they scored. Render it only for `dashboard.read`. */
export function CampaignResultsSection({ campaign }: { campaign: Campaign }) {
  const { filters, isFiltered, setFilters, reset } = useAnalyticsFilters();
  const { data, error, isPlaceholderData, refetch } = useCampaignResults(campaign.id, filters);

  // With nobody in the campaign there is nothing to filter.
  const showsFilters = isFiltered || !!data?.has_candidates;
  // One job is the whole campaign, so choosing it changes nothing.
  const jobs = campaign.jobs.length > 1 ? campaign.jobs : [];

  return (
    <section aria-labelledby="results-title" className="flex flex-col gap-4">
      <h2 id="results-title">Results</h2>
      {showsFilters && (
        <AnalyticsFilterBar
          label="Filter the results"
          jobLabel="Job"
          allJobsLabel="Every job"
          jobs={jobs.map(({ job_id: value, title }) => ({ value, label: title || 'Untitled job' }))}
          filters={filters}
          onChange={setFilters}
          onReset={reset}
        />
      )}
      <AsyncContent
        data={data}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading the results of this campaign…"
      >
        {(results) => (
          <div
            aria-busy={isPlaceholderData}
            className={cn(
              'flex flex-col gap-4 transition-opacity motion-reduce:transition-none',
              isPlaceholderData && 'opacity-60',
            )}
          >
            <CampaignResultsView results={results} isFiltered={isFiltered} />
          </div>
        )}
      </AsyncContent>
    </section>
  );
}
