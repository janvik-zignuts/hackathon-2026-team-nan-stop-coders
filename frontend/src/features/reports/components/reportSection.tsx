'use client';

import { CheckIcon, ChevronLeftIcon, ChevronRightIcon, FileSearchIcon, UserRoundIcon } from 'lucide-react';
import Link from 'next/link';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ApiError } from '@/lib/api/errors';
import { formatDay } from '@/lib/formatDate';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useReport } from '../api/hooks/useReport';
import { useSetReviewed } from '../api/hooks/useSetReviewed';
import type { ReportDialog } from '../dialog';
import { getStageDisplay } from '../labels';
import { REPORT_TABS, reportSearchParams, type ReportTab } from '../searchParams';
import type { Report } from '../types';
import { AnswersTab } from './answersTab';
import { ChecksTab } from './checksTab';
import { HistoryTab } from './historyTab';
import { NextActionPanel } from './nextActionPanel';
import { OverviewTab } from './overviewTab';
import { ReportDialogs } from './reportDialogs';
import { ReportSkeleton } from './reportSkeleton';
import { TeamTab } from './teamTab';

const TAB_LABELS: Record<ReportTab, string> = {
  overview: 'Overview',
  answers: 'Answers',
  checks: 'Checks',
  team: 'Team',
  history: 'History',
};

/** 404, or 422 for an address that is not an ID. Asking again cannot help. */
const isMissing = (error: Error | null) => error instanceof ApiError && (error.status === 404 || error.status === 422);

/** `applicationId` is one application, not the person: someone who applied twice has two. */
export function ReportSection({ applicationId }: { applicationId: string }) {
  const { data, error, refetch } = useReport(applicationId);

  if (isMissing(error)) return <ReportMissing applicationId={applicationId} />;
  if (data) return <ReportDetail key={data.id} report={data} />;
  if (!error) return <ReportSkeleton />;
  return (
    <>
      <PageHeader title="Report" />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()}>
        {() => null}
      </AsyncContent>
    </>
  );
}

function ReportMissing({ applicationId }: { applicationId: string }) {
  const { can } = usePermissions();
  const canOpenProfile = can('candidates.read');
  return (
    <EmptyState
      icon={<FileSearchIcon />}
      title="There is no report here"
      description={
        canOpenProfile
          ? 'People from a campaign have a report, and others once you set up an AI interview for them. Open the profile to see more.'
          : 'You can open the candidates of the campaigns you are assigned to. This one is not among them.'
      }
      actions={
        canOpenProfile ? (
          <div className="flex flex-wrap justify-center gap-3">
            <Button nativeButton={false} render={<Link href={`/candidates/${encodeURIComponent(applicationId)}`} />}>
              Open the profile
            </Button>
            <Button variant="outline" nativeButton={false} render={<Link href="/candidates" />}>
              See all candidates
            </Button>
          </div>
        ) : undefined
      }
    />
  );
}

function ReportDetail({ report }: { report: Report }) {
  const { can } = usePermissions();
  const [{ tab: urlTab }, setParams] = useQueryStates(reportSearchParams);
  const { resetPage } = usePagination();
  const [dialog, setDialog] = useState<ReportDialog | null>(null);

  const canRead = can('candidates.read');
  // The API gives the history only to people who may read every candidate.
  const tabs = REPORT_TABS.filter((item) => item !== 'history' || canRead);
  const tab = tabs.find((item) => item === urlTab) ?? 'overview';
  const status = getStageDisplay(report, !!report.withdrawn_at);
  const canOpenCampaign = can('campaigns.read') || can('candidates.review');
  const setReviewed = useSetReviewed(report.id);
  const toggleReviewed = () =>
    setReviewed.mutate(!report.reviewed_at, {
      onSuccess: () => notify.success(report.reviewed_at ? 'No longer marked as reviewed.' : 'Marked as reviewed.'),
      onError: ({ message }) => notify.danger(message),
    });

  const openTab = (next: ReportTab) => {
    void setParams({ tab: next, answer: null });
    // The page number belongs to the list of the earlier tab.
    resetPage();
  };
  const linkTo = (id: string) =>
    `/reports/${encodeURIComponent(id)}${tab === 'overview' ? '' : `?${new URLSearchParams({ tab })}`}`;

  return (
    <>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            <span className="min-w-0 wrap-anywhere">{report.name || 'Deleted candidate'}</span>
            <Badge variant={status.variant}>{status.label}</Badge>
          </span>
        }
        description={
          <>
            {report.job.title}.{' '}
            {report.type === 'NORMAL' ? (
              'Added without a campaign.'
            ) : (
              <>
                Applied through{' '}
                {canOpenCampaign ? (
                  <TextLink href={`/campaigns/${encodeURIComponent(report.campaign_id)}`} className="py-1">
                    {report.campaign_name}
                  </TextLink>
                ) : (
                  report.campaign_name
                )}
                .
              </>
            )}
            {report.reviewed_at &&
              ` Reviewed${report.reviewed_by ? ` by ${report.reviewed_by}` : ''} on ${formatDay(report.reviewed_at)}.`}
          </>
        }
        actions={
          <>
            {can('candidates.update') && !report.withdrawn_at && (
              <Button
                type="button"
                variant="outline"
                disabled={setReviewed.isPending}
                aria-busy={setReviewed.isPending}
                onClick={toggleReviewed}
              >
                <CheckIcon aria-hidden />
                {setReviewed.isPending ? 'Saving…' : report.reviewed_at ? 'Mark as not reviewed' : 'Mark as reviewed'}
              </Button>
            )}
            {canRead && (
              <Button
                variant="outline"
                nativeButton={false}
                render={<Link href={`/candidates/${encodeURIComponent(report.id)}`} />}
              >
                <UserRoundIcon aria-hidden />
                Open profile
              </Button>
            )}
            {report.previous_id && (
              <Button
                variant="outline"
                size="icon"
                nativeButton={false}
                aria-label="Previous candidate"
                render={<Link href={linkTo(report.previous_id)} />}
              >
                <ChevronLeftIcon aria-hidden />
              </Button>
            )}
            {report.next_id && (
              <Button
                variant="outline"
                size="icon"
                nativeButton={false}
                aria-label="Next candidate"
                render={<Link href={linkTo(report.next_id)} />}
              >
                <ChevronRightIcon aria-hidden />
              </Button>
            )}
          </>
        }
      />

      <NextActionPanel report={report} onOpenDialog={setDialog} onOpenTab={openTab} />

      <Tabs
        value={tab}
        onValueChange={(value) => openTab(tabs.find((item) => item === value) ?? 'overview')}
        className="gap-6"
      >
        <TabsList
          variant="line"
          aria-label="Parts of the report"
          className="w-full justify-start gap-2 overflow-x-auto border-b p-0 group-data-horizontal/tabs:h-auto"
        >
          {tabs.map((value) => (
            <TabsTrigger
              key={value}
              value={value}
              className="h-11 flex-none px-4 text-base font-bold after:h-[3px] after:bg-primary group-data-horizontal/tabs:after:bottom-0 data-active:text-primary"
            >
              {TAB_LABELS[value]}
              {value === 'checks' && report.warnings_to_check > 0 && (
                <Badge variant="warning">
                  {report.warnings_to_check}
                  <span className="sr-only"> to check</span>
                </Badge>
              )}
            </TabsTrigger>
          ))}
        </TabsList>

        {/* A closed tab is not rendered, so its data is asked for only when someone opens it. */}
        <TabsContent value="overview" className="text-base">
          <OverviewTab report={report} onOpenDialog={setDialog} />
        </TabsContent>
        <TabsContent value="answers" className="text-base">
          <AnswersTab report={report} />
        </TabsContent>
        <TabsContent value="checks" className="text-base">
          <ChecksTab report={report} />
        </TabsContent>
        <TabsContent value="team" className="text-base">
          <TeamTab report={report} />
        </TabsContent>
        {canRead && (
          <TabsContent value="history" className="text-base">
            <HistoryTab report={report} />
          </TabsContent>
        )}
      </Tabs>

      <ReportDialogs report={report} dialog={dialog} onClose={() => setDialog(null)} />
    </>
  );
}
