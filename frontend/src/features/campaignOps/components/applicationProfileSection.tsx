'use client';

import { redirect } from 'next/navigation';

import { AsyncContent } from '@/components/asyncContent';
import { KeyValueList } from '@/components/keyValueList';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { StageBadges } from '@/components/stageBadges';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { sourceLabels } from '@/lib/candidateStage';
import { formatDateTime, formatDay } from '@/lib/formatDate';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useApplication } from '../api/hooks/useApplication';
import type { ApplicationDetail } from '../types';
import { ApplicationActions, ApplicationProgress, ReportButton, type InterviewSlots } from './applicationHiring';
import { RequestsPanel } from './profile/requestsPanel';
import { ResumePanel } from './profile/resumePanel';
import { RulePanel } from './profile/rulePanel';

export function ApplicationProfileSection({ applicationId, ...slots }: InterviewSlots & { applicationId: string }) {
  const application = useApplication(applicationId);
  const { canAccess } = usePermissions();
  const canOpenCandidates = canAccess({ module: 'candidates', permissions: ['candidates.read'] });
  return (
    <AsyncContent
      data={application.data}
      error={application.error}
      onRetry={() => void application.refetch()}
      loadingLabel="Loading the profile…"
    >
      {(data) => {
        // Someone added to an opening is in no campaign: the API only keeps their rounds in a hidden one.
        if (data.candidate_type === 'NORMAL' && canOpenCandidates)
          redirect(`/candidates/${encodeURIComponent(data.id)}`);
        return <Profile key={data.id} application={data} {...slots} />;
      }}
    </AsyncContent>
  );
}

function Profile({ application, invitation, interviewResults }: InterviewSlots & { application: ApplicationDetail }) {
  const { campaign_id: campaignId, support } = application;
  const { can } = usePermissions();
  // The whole team sees more than an interviewer, who has only `candidates.review`.
  const canRead = can('candidates.read');
  const isRemoved = !!application.withdrawn_at;
  const help = [
    support?.extra_time && '50% more time',
    support?.text_only && 'answers by text only',
    support?.camera_off && 'no camera checks',
  ].filter(Boolean);
  const isCampaign = application.candidate_type === 'CAMPAIGN';
  const notGiven = (value: string | number | null) => (value === null || value === '' ? 'Not given' : value);
  const neighbours = [
    { id: application.previous_id, label: 'Previous candidate' },
    { id: application.next_id, label: 'Next candidate' },
  ];

  return (
    <>
      <PageHeader
        title={application.name}
        description={`${application.job.title}. Applied on ${formatDay(application.applied_at)} through ${application.campaign_name}.`}
        actions={
          <>
            <Badge variant={isCampaign ? 'sun' : 'secondary'}>{isCampaign ? 'Campaign' : 'Normal'}</Badge>
            <StageBadges stage={application.stage} onHold={application.on_hold} />
            <ReportButton application={application} />
          </>
        }
      />
      <nav aria-label="Other candidates" className="flex flex-wrap gap-4">
        {neighbours.map(
          ({ id, label }) =>
            id && (
              <TextLink key={label} href={`/campaigns/${campaignId}/candidates/${id}`}>
                {label}
              </TextLink>
            ),
        )}
      </nav>
      {isRemoved && <p>This person&apos;s data was removed on their request. The stage and the decisions stay.</p>}
      {canRead && <RequestsPanel application={application} />}
      <SplitLayout>
        <div className="flex min-w-0 flex-col gap-6">
          <Panel tone="sun">
            <h2>Where this person came from</h2>
            <KeyValueList
              items={[
                { label: 'Type', value: isCampaign ? 'Campaign' : 'Normal' },
                { label: 'Source', value: sourceLabels[application.source] },
                { label: 'Campaign', value: application.campaign_name },
                { label: 'Job', value: application.job.title },
                {
                  label: 'Data notice',
                  value: application.data_notice_accepted_at
                    ? `Accepted ${formatDateTime(application.data_notice_accepted_at)}`
                    : 'Not accepted yet',
                },
                ...(help.length ? [{ label: 'Approved help', value: help.join(', ') }] : []),
              ]}
            />
          </Panel>
          <Panel>
            <h2>Application details</h2>
            <KeyValueList
              items={[
                { label: 'Email', value: notGiven(application.email) },
                { label: 'Phone', value: notGiven(application.phone) },
                { label: 'City', value: notGiven(application.location) },
                { label: 'Degree', value: notGiven(application.degree) },
                { label: 'Graduation year', value: notGiven(application.graduation_year) },
                { label: 'Marks in percent', value: notGiven(application.marks_percent) },
                { label: 'Experience in years', value: notGiven(application.experience_years) },
              ]}
            />
          </Panel>
          {!isRemoved && <ResumePanel applicationId={application.id} />}
          <RulePanel application={application} />
          <ApplicationProgress application={application} interviewResults={interviewResults} />
        </div>

        <ApplicationActions application={application} invitation={invitation} />
      </SplitLayout>
    </>
  );
}
