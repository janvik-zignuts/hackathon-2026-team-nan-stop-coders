'use client';

import { MegaphoneIcon, SearchIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useRef } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { useFlip } from '@/lib/motion/useFlip';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { CREATE_RULE } from '../access';
import { useCampaigns } from '../api/hooks/useCampaigns';
import { useCopyCampaign } from '../api/hooks/useCopyCampaign';
import { getErrorText, STATUS_DISPLAY } from '../display';
import { getSetupPath, STATUS_FILTERS, type CampaignFilters } from '../searchParams';
import { useCampaignFilters } from '../useCampaignFilters';
import { CampaignCard } from './campaignCard';
import { CreateCampaignButton } from './campaignListHeader';
import { CampaignCardsSkeleton, CampaignListSkeleton, GRID_CLASSNAME } from './campaignListSkeleton';

const STATUS_OPTIONS = STATUS_FILTERS.map((value) => ({
  value,
  label: value === 'all' ? 'All campaigns' : STATUS_DISPLAY[value].label,
}));

export function CampaignListSection() {
  const router = useRouter();
  const { can, canAccess } = usePermissions();
  const { filters, setFilters } = useCampaignFilters();
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination();
  const campaigns = useCampaigns({
    search: filters.search,
    status: filters.status === 'all' ? undefined : filters.status,
    page,
    page_size: pageSize,
  });
  const copy = useCopyCampaign();
  const listRef = useRef<HTMLUListElement>(null);
  const capture = useFlip(listRef, filters.status);
  const isRefreshing = campaigns.isPlaceholderData;
  useClampPage(isRefreshing ? undefined : campaigns.data?.total);

  const canCopy = canAccess(CREATE_RULE);
  const isFiltered = !!filters.search || filters.status !== 'all';
  const change = (patch: Partial<CampaignFilters>) => {
    setFilters(patch);
    resetPage();
  };
  const makeCopy = (id: string) => {
    if (copy.isPending) return;
    copy.mutate(id, {
      onSuccess: (campaign) => {
        notify.success('Copied as a new draft. Check the name and dates.');
        router.push(getSetupPath(campaign.id, 'details'));
      },
      onError: (error) => notify.danger(getErrorText(error)),
    });
  };

  return (
    <AsyncContent
      data={campaigns.data}
      error={campaigns.error}
      onRetry={() => void campaigns.refetch()}
      loadingLabel="Loading campaigns…"
      skeleton={<CampaignListSkeleton />}
    >
      {({ items, total }) =>
        !total && !isFiltered && !isRefreshing ? (
          <FirstCampaign canReadAll={can('campaigns.read')} canCreate={canCopy} />
        ) : (
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <TextInput
                type="search"
                label="Search campaigns"
                placeholder="Name of a campaign or position"
                startIcon={<SearchIcon />}
                maxLength={200}
                value={filters.search}
                debounceMs={300}
                onValueChange={(search) => change({ search })}
                containerClassName="min-w-0 flex-1 basis-64 sm:max-w-md"
              />
            </div>
            <FilterPills
              label="Filter by status"
              value={filters.status}
              options={STATUS_OPTIONS}
              onValueChange={(status) => {
                capture();
                change({ status });
              }}
            />
            <p role="status" className="text-muted-foreground">
              {copy.isPending
                ? 'Making a copy…'
                : isRefreshing
                  ? 'Updating campaigns…'
                  : `Showing ${items.length} of ${total}`}
            </p>
            {isRefreshing ? (
              <CampaignCardsSkeleton count={items.length || 6} />
            ) : items.length ? (
              <ul ref={listRef} {...REVEAL_GROUP} className={GRID_CLASSNAME}>
                {items.map((campaign) => (
                  <li key={campaign.id} data-flip-id={campaign.id}>
                    <CampaignCard
                      campaign={campaign}
                      canUpdate={can('campaigns.update')}
                      onCopy={canCopy ? () => makeCopy(campaign.id) : undefined}
                    />
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState
                title="No matches"
                description="Try another search or status."
                actions={
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      change({ search: '', status: 'all' });
                      resetPage();
                    }}
                  >
                    Clear filters
                  </Button>
                }
              />
            )}
            <PageControls
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          </div>
        )
      }
    </AsyncContent>
  );
}

function FirstCampaign({ canReadAll, canCreate }: { canReadAll: boolean; canCreate: boolean }) {
  // Without `campaigns.read` the API lists only the campaigns that this person reviews.
  if (!canReadAll) {
    return (
      <EmptyState
        icon={<MegaphoneIcon />}
        title="No campaigns assigned to you yet"
        description="When your team makes you a reviewer of a campaign, it shows here."
      />
    );
  }
  return (
    <EmptyState
      icon={<MegaphoneIcon />}
      title="No campaigns yet"
      description={
        canCreate
          ? 'Create the first one. You get one link that you can share anywhere.'
          : 'Campaigns show here once someone in your team creates one.'
      }
      actions={<CreateCampaignButton />}
    />
  );
}
