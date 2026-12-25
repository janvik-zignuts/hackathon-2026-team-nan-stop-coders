'use client';

import { AsyncContent } from '@/components/asyncContent';

import { useComparison } from '../api/hooks/useComparison';
import { ComparisonView } from './comparisonView';

export function ComparisonSection() {
  const { data, error, refetch } = useComparison();
  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the comparison…">
      {(comparison) => <ComparisonView comparison={comparison} />}
    </AsyncContent>
  );
}
