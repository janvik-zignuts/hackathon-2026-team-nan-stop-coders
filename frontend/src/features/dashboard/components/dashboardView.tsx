import { BriefcaseIcon, CirclePauseIcon, MegaphoneIcon, TicketIcon } from 'lucide-react';
import Link from 'next/link';
import type { ReactNode } from 'react';

import { BarList } from '@/components/barList';
import { EmptyState } from '@/components/emptyState';
import { HeroBand } from '@/components/heroBand';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { StatPanel } from '@/components/statPanel';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { STAGES, stageDisplay } from '@/lib/candidateStage';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';
import { plural } from '@/lib/plural';
import { Can } from '@/lib/rbac/can';
import { cn } from '@/lib/utils';

import type { DashboardSummary } from '../types';
import { RecentInterviewsTable } from './recentInterviewsTable';
import { WaitingPanel } from './waitingPanel';

type DashboardViewProps = {
  summary: DashboardSummary;
  isFiltered: boolean;
  /** The numbers of the filters before are still showing. */
  isUpdating: boolean;
  /** Changes everything below it, and nothing above it. */
  filterBar: ReactNode;
  /** Everyone who waits, in place of the first few. */
  allWaiting: ReactNode;
  /** Below the title, also before the first campaign. */
  creditsNotice: ReactNode;
};

export function DashboardView({
  summary,
  isFiltered,
  isUpdating,
  filterBar,
  allWaiting,
  creditsNotice,
}: DashboardViewProps) {
  if (!summary.has_campaigns) {
    return (
      <>
        <PageHeader title="Dashboard" />
        {creditsNotice}
        <EmptyState
          title="No campaigns yet"
          description="Your numbers show up here when the first campaign has candidates."
          actions={
            <Can permissions={['campaigns.create']}>
              <Button nativeButton={false} render={<Link href="/campaigns/new" />}>
                Create your first campaign
              </Button>
            </Can>
          }
        />
      </>
    );
  }

  const { open_jobs, open_campaigns, draft_campaigns, candidates, on_hold, stages, actions, credits_left } = summary;
  const largest = Math.max(1, ...STAGES.map((stage) => stages[stage] ?? 0));

  return (
    <>
      <HeroBand
        title={
          actions.total === 0
            ? 'Nothing is waiting for you'
            : `${plural(actions.total, 'candidate')} ${actions.total === 1 ? 'needs' : 'need'} you`
        }
        description={
          actions.total === 0
            ? 'Candidates show up here when they need your decision or your help.'
            : 'Open them under “Waiting for you” to decide, approve or answer.'
        }
        actions={
          <>
            <Can anyPermission={['campaigns.read', 'candidates.review']}>
              <Button variant="sun" nativeButton={false} render={<Link href="/campaigns" />}>
                See campaigns
              </Button>
            </Can>
            <Can permissions={['campaigns.create']}>
              <Button
                variant="outline"
                className="text-foreground"
                nativeButton={false}
                render={<Link href="/campaigns/new" />}
              >
                Create a campaign
              </Button>
            </Can>
          </>
        }
        // eslint-disable-next-line @next/next/no-img-element -- next/image does not optimise SVG, and the file animates itself
        picture={<img src="/brand/interviewers.svg" alt="" width={400} height={230} className="h-auto w-full" />}
      />

      {creditsNotice}

      <div {...REVEAL_GROUP} className="grid gap-4 sm:grid-cols-[repeat(auto-fit,minmax(14rem,1fr))]">
        <StatPanel
          tone="mint"
          icon={<BriefcaseIcon />}
          title="Active openings"
          value={open_jobs}
          description="Taking candidates now."
        />
        <StatPanel
          icon={<MegaphoneIcon />}
          title="Open campaigns"
          value={open_campaigns}
          description={
            draft_campaigns > 0
              ? `${draft_campaigns} more ${draft_campaigns === 1 ? 'is' : 'are'} saved as a draft.`
              : 'No drafts are waiting.'
          }
        />
        {credits_left !== null && (
          <StatPanel
            tone="coral"
            icon={<TicketIcon />}
            title="Interview credits left"
            value={credits_left}
            description="For your whole organisation."
          />
        )}
      </div>

      <Can anyPermission={['candidates.read', 'candidates.review']}>
        <WaitingPanel actions={actions} allWaiting={allWaiting} />
      </Can>

      {filterBar}

      <div
        aria-busy={isUpdating}
        className={cn(
          'flex flex-col gap-6 transition-opacity motion-reduce:transition-none',
          isUpdating && 'opacity-60',
        )}
      >
        {/* Follows the room beside the sidebar, not the screen. Both halves are always equally tall. */}
        <div className="@container">
          <div className="grid gap-4 @4xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
            <Panel aria-labelledby="stages-title">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 id="stages-title">Candidates by stage</h2>
                <span className="text-muted-foreground tabular-nums">{candidates} in total</span>
              </div>
              {candidates === 0 ? (
                <p className="text-muted-foreground">
                  {isFiltered ? 'No candidates match. Try another opening or other days.' : 'No one has applied yet.'}
                </p>
              ) : (
                <BarList
                  className="grow justify-between panel:[&>li]:grid-cols-[7.5rem_minmax(0,1fr)_2rem]"
                  items={STAGES.map((stage) => {
                    const { label } = stageDisplay[stage];
                    const count = stages[stage] ?? 0;
                    return {
                      key: stage,
                      label,
                      percent: (count / largest) * 100,
                      value: count,
                      barLabel: `${label}: ${plural(count, 'candidate')}`,
                    };
                  })}
                />
              )}
            </Panel>
            <StatPanel
              tone="sun"
              icon={<CirclePauseIcon />}
              title="On hold"
              value={on_hold}
              description="Not decided yet."
            />
          </div>
        </div>

        <Can anyPermission={['candidates.read', 'candidates.review']}>
          <section aria-labelledby="recent-title" className="flex flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-x-3">
              <h2 id="recent-title">Recent interviews</h2>
              <Can permissions={['candidates.read']}>
                <TextLink href="/candidates">See all candidates</TextLink>
              </Can>
            </div>
            <RecentInterviewsTable interviews={summary.recent_interviews} isFiltered={isFiltered} />
          </section>
        </Can>
      </div>
    </>
  );
}
