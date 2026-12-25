'use client';

import { AsyncContent } from '@/components/asyncContent';

import { useOverview } from '../api/hooks/useOverview';
import { OverviewSkeleton } from './overviewSkeleton';
import { OverviewView } from './overviewView';

export function OverviewSection() {
  const { data, error, refetch } = useOverview();

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the dashboard…"
      skeleton={<OverviewSkeleton />}
    >
      {(overview) => <OverviewView overview={overview} />}
    </AsyncContent>
  );
}
