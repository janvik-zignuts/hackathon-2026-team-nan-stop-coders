'use client';

import type { ReactNode } from 'react';

import { AnalyticsFilterBar } from '@/components/analyticsFilterBar';
import { AsyncContent } from '@/components/asyncContent';
import { useAnalyticsFilters } from '@/lib/hooks/useAnalyticsFilters';

import { useDashboardSummary } from '../api/hooks/useDashboardSummary';
import { useJobOptions } from '../api/hooks/useJobOptions';
import { DashboardView } from './dashboardView';

type DashboardSectionProps = {
  /** The full list behind "Show all". It loads only when asked for. */
  allWaiting: ReactNode;
  /** What the owner needs to know about the credits. */
  creditsNotice: ReactNode;
};

export function DashboardSection({ allWaiting, creditsNotice }: DashboardSectionProps) {
  const { filters, isFiltered, setFilters, reset } = useAnalyticsFilters();
  const { data, error, isPlaceholderData, refetch } = useDashboardSummary(filters);
  const jobs = useJobOptions().data?.items ?? [];

  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading your dashboard…">
      {(summary) => (
        <DashboardView
          summary={summary}
          isFiltered={isFiltered}
          isUpdating={isPlaceholderData}
          allWaiting={allWaiting}
          creditsNotice={creditsNotice}
          filterBar={
            <AnalyticsFilterBar
              label="Filter candidates and interviews"
              jobLabel="Opening"
              allJobsLabel="All openings"
              jobs={jobs.map(({ id, title }) => ({ value: id, label: title }))}
              filters={filters}
              onChange={setFilters}
              onReset={reset}
            />
          }
        />
      )}
    </AsyncContent>
  );
}
