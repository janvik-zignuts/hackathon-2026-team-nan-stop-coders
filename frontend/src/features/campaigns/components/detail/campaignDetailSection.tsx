'use client';

import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useQueryStates } from 'nuqs';
import { type ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { cn } from '@/lib/utils';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCampaign } from '../../api/hooks/useCampaign';
import { count, describeDates, getName, STATUS_DISPLAY } from '../../display';
import { campaignTabSearchParams, getSetupPath, type CampaignTab } from '../../searchParams';
import type { Campaign, PositionStatus } from '../../types';
import { CampaignNotFound, isMissingCampaign } from '../campaignNotFound';
import { ApplyLinkPanel } from './applyLinkPanel';
import { CampaignActions } from './campaignActions';
import { CampaignDetailSkeleton } from './campaignDetailSkeleton';
import { CampaignPositions } from './campaignPositions';
import { ProgressPanel } from './progressPanel';

export type CampaignSlotProps = {
  campaignId: string;
  jobs: { id: string; title: string; status: PositionStatus }[];
  /** People can be added and moved on. */
  canChange: boolean;
};

type CampaignDetailSectionProps = {
  campaignId: string;
  /** Both belong to another feature, so the page passes them in. */
  renderCandidates: (props: CampaignSlotProps) => ReactNode;
  renderResults: (props: CampaignSlotProps) => ReactNode;
};

const TAB_LABELS: Record<CampaignTab, string> = { candidates: 'Candidates', results: 'Results' };

export function CampaignDetailSection({ campaignId, ...slots }: CampaignDetailSectionProps) {
  const { data, error, refetch } = useCampaign(campaignId);

  if (!data && isMissingCampaign(error)) return <CampaignNotFound />;
  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the campaign…"
      skeleton={<CampaignDetailSkeleton />}
    >
      {(campaign) => <Detail campaign={campaign} {...slots} />}
    </AsyncContent>
  );
}

function Detail({
  campaign,
  renderCandidates,
  renderResults,
}: Omit<CampaignDetailSectionProps, 'campaignId'> & { campaign: Campaign }) {
  const { id, status, jobs, setup } = campaign;
  const { label, badge } = STATUS_DISPLAY[status];
  const header = (
    <PageHeader
      title={
        <>
          {getName(campaign)}{' '}
          <Badge variant={badge} className="align-middle tracking-normal">
            {label}
          </Badge>
        </>
      }
      description={`${count(jobs.length, 'position')}, ${count(campaign.openings, 'opening')}. ${describeDates(campaign)}.`}
      actions={status !== 'draft' && <CampaignActions campaign={campaign} />}
    />
  );

  if (status === 'draft') {
    return (
      <>
        {header}
        <EmptyState
          title="This campaign is not published yet"
          description={
            setup
              ? 'Finish the setup and publish it. Candidates and results show here after that.'
              : 'Your team is still setting it up. Candidates and results show here after that.'
          }
          // Not opened by itself: the back button of the setup leads here.
          actions={
            setup && (
              <Button nativeButton={false} render={<Link href={getSetupPath(id)} />}>
                Finish setup
              </Button>
            )
          }
        />
      </>
    );
  }

  const hasLink = !!setup?.public_slug && !!setup.public_url;
  const slotProps: CampaignSlotProps = {
    campaignId: id,
    jobs: jobs.map(({ job_id, title, status: positionStatus }) => ({ id: job_id, title, status: positionStatus })),
    // While a campaign is paused, the API refuses new people and nobody can start a step.
    canChange: status === 'published',
  };

  return (
    <>
      {header}
      <div className={cn('grid items-start gap-4', hasLink && 'lg:grid-cols-2')}>
        {setup?.public_slug && setup.public_url && (
          <ApplyLinkPanel campaign={campaign} slug={setup.public_slug} url={setup.public_url} />
        )}
        <ProgressPanel campaignId={id} />
      </div>
      <CampaignPositions campaign={campaign} />
      <PeopleTabs candidates={renderCandidates(slotProps)} results={renderResults(slotProps)} />
    </>
  );
}

function PeopleTabs({ candidates, results }: Record<CampaignTab, ReactNode>) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { can } = usePermissions();
  const [{ tab }] = useQueryStates(campaignTabSearchParams);

  const tabs: CampaignTab[] = [];
  if (can('candidates.read') || can('candidates.review')) tabs.push('candidates');
  if (can('dashboard.read')) tabs.push('results');
  const current = tab && tabs.includes(tab) ? tab : tabs[0];
  if (!current) return null;

  // Each tab has its own filters and page number. Only the chosen position counts for both.
  const open = (next: CampaignTab) => {
    const jobId = searchParams.get('job_id');
    const query = new URLSearchParams({ tab: next, ...(jobId && { job_id: jobId }) });
    router.push(`${pathname}?${query}`, { scroll: false });
  };

  const content = { candidates, results };
  return (
    <Tabs value={current} onValueChange={(value) => open(value as CampaignTab)} className="gap-6">
      <TabsList
        variant="line"
        className="w-full justify-start gap-2 overflow-x-auto border-b p-0 group-data-horizontal/tabs:h-auto"
      >
        {tabs.map((value) => (
          <TabsTrigger
            key={value}
            value={value}
            className="h-11 flex-none px-4 text-base font-bold after:h-[3px] after:bg-primary group-data-horizontal/tabs:after:bottom-0 data-active:text-primary"
          >
            {TAB_LABELS[value]}
          </TabsTrigger>
        ))}
      </TabsList>
      {tabs.map((value) => (
        <TabsContent key={value} value={value} className="text-base">
          {content[value]}
        </TabsContent>
      ))}
    </Tabs>
  );
}
