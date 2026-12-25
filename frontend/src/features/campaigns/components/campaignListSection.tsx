'use client';

import { PlusIcon } from 'lucide-react';
import Link from 'next/link';
import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { PageHeader } from '@/components/pageHeader';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { useDebouncedValue } from '@/lib/hooks/useDebouncedValue';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';
import { Can } from '@/lib/rbac/can';

import { useCampaigns } from '../api/hooks/useCampaigns';
import { campaignStatusDisplay } from '../display';
import { campaignListSearchParams } from '../searchParams';
import { CAMPAIGN_STATUSES } from '../types';
import { CampaignCard } from './campaignCard';
import { CandidateTypes } from './candidateTypes';

const FILTERS = [
  { value: 'all', label: 'All campaigns' },
  ...CAMPAIGN_STATUSES.map((status) => ({ value: status, label: campaignStatusDisplay[status].label })),
] as const;

export function CampaignListSection() {
  const [{ status, q, page, page_size }, setParams] = useQueryStates(campaignListSearchParams);
  const search = useDebouncedValue(q.trim());
  const campaigns = useCampaigns({ search, status: status === 'all' ? undefined : status, page, page_size });
  const { session } = useAuth();
  const isFiltered = status !== 'all' || !!search;

  return (
    <>
      <PageHeader
        title="Campaigns"
        description="Hire for one or more jobs with one link to apply."
        actions={
          <>
            <Can permissions={['candidates.read']}>
              <Button variant="ghost" nativeButton={false} render={<Link href="/campaigns/messages" />}>
                Messages
              </Button>
              {session?.is_owner && (
                <Button variant="ghost" nativeButton={false} render={<Link href="/campaigns/deletion-requests" />}>
                  Deletion requests
                </Button>
              )}
              <Button variant="outline" nativeButton={false} render={<Link href="/campaigns/candidates" />}>
                See all candidates
              </Button>
            </Can>
            <Can permissions={['campaigns.create']}>
              <Button nativeButton={false} render={<Link href="/campaigns/new" />}>
                <PlusIcon aria-hidden />
                Create a campaign
              </Button>
            </Can>
          </>
        }
      />
      <TextInput
        type="search"
        label="Search by name"
        autoComplete="off"
        value={q}
        containerClassName="max-w-md"
        onValueChange={(next) => void setParams({ q: next, page: 1 }, { history: 'replace' })}
      />
      <FilterPills
        label="Filter by status"
        options={FILTERS}
        value={status}
        onValueChange={(next) => void setParams({ status: next, page: 1 }, { history: 'replace' })}
      />
      <AsyncContent
        data={campaigns.data}
        error={campaigns.error}
        onRetry={() => void campaigns.refetch()}
        loadingLabel="Loading campaigns…"
      >
        {({ items, total }) =>
          items.length ? (
            <>
              <ul
                {...REVEAL_GROUP}
                aria-busy={campaigns.isPlaceholderData}
                className="grid grid-cols-[repeat(auto-fit,minmax(min(26.25rem,100%),1fr))] gap-4 transition-opacity aria-busy:opacity-60"
              >
                {items.map((campaign) => (
                  <li key={campaign.id}>
                    <CampaignCard campaign={campaign} />
                  </li>
                ))}
              </ul>
              <PageControls
                page={page}
                pageSize={page_size}
                total={total}
                onPageChange={(next) => void setParams((current) => ({ page: next(current.page) }))}
                onPageSizeChange={(size) => void setParams({ page_size: size, page: 1 }, { history: 'replace' })}
              />
            </>
          ) : (
            <EmptyState
              title={isFiltered || page > 1 ? 'No campaigns match' : 'No campaigns yet'}
              description={
                isFiltered || page > 1
                  ? 'Try another word or status.'
                  : 'Create one to get a link people can apply with.'
              }
              actions={
                (isFiltered || page > 1) && (
                  <Button type="button" variant="outline" onClick={() => void setParams(null)}>
                    Show all campaigns
                  </Button>
                )
              }
            />
          )
        }
      </AsyncContent>
      <CandidateTypes />
    </>
  );
}
