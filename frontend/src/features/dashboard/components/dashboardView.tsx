import { BriefcaseIcon, CircleCheckBigIcon, GaugeIcon } from 'lucide-react';
import Link from 'next/link';

import { BarList } from '@/components/barList';
import { HeroBand } from '@/components/heroBand';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { StatPanel } from '@/components/statPanel';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { candidateStatusDisplay } from '@/lib/candidateStatus';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';
import { Can } from '@/lib/rbac/can';

import type { DashboardSummary } from '../types';
import { RecentInterviewsTable } from './recentInterviewsTable';

export function DashboardView({ summary }: { summary: DashboardSummary }) {
  const { statusCounts, openJobs, draftJobs, averageScore, invitedCount, finishedCount, recentInterviews } = summary;
  const waiting = statusCounts.find(({ status }) => status === 'completed')?.count ?? 0;
  const total = statusCounts.reduce((sum, { count }) => sum + count, 0);
  const largest = Math.max(1, ...statusCounts.map(({ count }) => count));
  const completionRate = invitedCount ? Math.round((finishedCount / invitedCount) * 100) : 0;

  return (
    <>
      <HeroBand
        title={
          waiting === 0
            ? 'No candidates are waiting for your decision'
            : `${waiting} ${waiting === 1 ? 'candidate is' : 'candidates are'} ready for your decision`
        }
        description={
          waiting === 0
            ? 'Finished interviews show up here with their scores.'
            : 'Their interviews are scored. Read the reasons, then shortlist, hold or reject.'
        }
        actions={
          <>
            <Button variant="sun" nativeButton={false} render={<Link href="/candidates?status=completed" />}>
              Review reports
            </Button>
            <Can permissions={['campaigns.create']}>
              <Button
                variant="outline"
                className="text-foreground"
                nativeButton={false}
                render={<Link href="/positions/new" />}
              >
                Create a position
              </Button>
            </Can>
          </>
        }
        // eslint-disable-next-line @next/next/no-img-element -- next/image does not optimise SVG, and the file animates itself
        picture={<img src="/brand/interviewers.svg" alt="" width={400} height={230} className="h-auto w-full" />}
      />

      {/* Follows the room beside the sidebar, not the screen. Both halves are always equally tall. */}
      <div className="@container">
        <div {...REVEAL_GROUP} className="grid gap-4 @4xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <Panel aria-labelledby="status-title">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="status-title">Candidates by status</h2>
              <span className="text-muted-foreground tabular-nums">{total} in total</span>
            </div>
            <BarList
              className="grow justify-between panel:[&>li]:grid-cols-[7.5rem_minmax(0,1fr)_2rem]"
              items={statusCounts.map(({ status, count }) => {
                const { label } = candidateStatusDisplay[status];
                return {
                  key: status,
                  label,
                  percent: (count / largest) * 100,
                  value: count,
                  barLabel: `${label}: ${count} ${count === 1 ? 'candidate' : 'candidates'}`,
                };
              })}
            />
          </Panel>
          <div className="grid gap-4 @md:grid-cols-2">
            <StatPanel
              tone="mint"
              icon={<BriefcaseIcon />}
              title="Open positions"
              value={openJobs}
              description={
                draftJobs > 0 ? `${draftJobs} more ${draftJobs === 1 ? 'is' : 'are'} saved as a draft.` : null
              }
            />
            <StatPanel
              tone="sun"
              icon={<GaugeIcon />}
              title="Average score"
              value={averageScore}
              unit="of 100"
              description={`Across ${finishedCount} finished assessments.`}
            />
            <StatPanel
              tone="coral"
              icon={<CircleCheckBigIcon />}
              title="Completion rate"
              value={`${completionRate}%`}
              description={`${finishedCount} of ${invitedCount} invited candidates finished.`}
              className="@md:col-span-2"
            >
              <ProgressBar value={completionRate} label="Completion rate" className="my-2" />
            </StatPanel>
          </div>
        </div>
      </div>

      <section aria-labelledby="recent-title" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-x-3">
          <h2 id="recent-title">Recent interviews</h2>
          <TextLink href="/candidates">See all candidates</TextLink>
        </div>
        {recentInterviews.length ? (
          <RecentInterviewsTable interviews={recentInterviews} />
        ) : (
          <p className="text-muted-foreground">No interviews are finished yet.</p>
        )}
      </section>
    </>
  );
}
