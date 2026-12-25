'use client';

import { AsyncContent } from '@/components/asyncContent';

import { useDashboardSummary } from '../api/hooks/useDashboardSummary';
import { DashboardView } from './dashboardView';

export function DashboardSection() {
  const { data, error, refetch } = useDashboardSummary();
  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading your dashboard…">
      {(summary) => <DashboardView summary={summary} />}
    </AsyncContent>
  );
}
