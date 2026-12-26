'use client';

import { UsersIcon } from 'lucide-react';
import Link from 'next/link';
import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { ApiError } from '@/lib/api/errors';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useComparison } from '../api/hooks/useComparison';
import { compareSearchParams } from '../searchParams';
import { ComparisonView } from './comparisonView';

const MIN_PEOPLE = 2;
const MAX_PEOPLE = 4;

export function ComparisonSection() {
  const [{ campaign, job_id, ids: urlIds }] = useQueryStates(compareSearchParams);
  const ids = [...new Set(urlIds.filter(Boolean))];
  const isComplete = !!campaign && !!job_id && ids.length >= MIN_PEOPLE && ids.length <= MAX_PEOPLE;
  const { data, error, refetch } = useComparison(isComplete ? { campaignId: campaign, jobId: job_id, ids } : null);
  const { can } = usePermissions();

  // Not found, or someone is not in this position. Asking again cannot help.
  const isWrong = error instanceof ApiError && (error.status === 404 || error.status === 422);
  if (!isComplete || isWrong) {
    return (
      <>
        <PageHeader title="Compare candidates" />
        <EmptyState
          icon={<UsersIcon />}
          title={isWrong ? 'These people cannot be compared' : 'Choose who to compare'}
          description="Open a campaign, choose 2 to 4 people of the same position in the list, then press Compare."
          actions={
            can('campaigns.read') ? (
              <Button nativeButton={false} render={<Link href="/campaigns" />}>
                Open campaigns
              </Button>
            ) : undefined
          }
        />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Compare candidates"
        description={`${data ? `${data.job.title}. ` : ''}The same position and skills for everyone.`}
        actions={
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href={`/campaigns/${encodeURIComponent(campaign)}?tab=candidates`} />}
          >
            Change people
          </Button>
        }
      />
      <AsyncContent
        data={data}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading the comparison…"
        skeleton={<Skeleton className="h-96 rounded-xl" />}
      >
        {(comparison) => <ComparisonView comparison={comparison} />}
      </AsyncContent>
    </>
  );
}
