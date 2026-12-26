'use client';

import { StageBadges } from '@/components/stageBadges';
import { CopyIcon, FileTextIcon, LinkIcon, LoaderCircleIcon } from 'lucide-react';
import Link from 'next/link';
import { useId, type ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { KeyValueList } from '@/components/keyValueList';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { sourceLabels } from '@/lib/candidateStage';
import { copyLink } from '@/lib/copyLink';
import { formatDateTime, formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';
import { usePermissions } from '@/lib/rbac/usePermissions';
import { isCall } from '@/lib/roundKind';

import { useApplication } from '../api/hooks/useApplication';
import { usePersonalLink } from '../api/hooks/usePersonalLink';
import { errorText } from '../display';
import type { ApplicationDetail } from '../types';
import { DecisionPanel } from './decisionPanel';
import { MessageList } from './messageList';
import { AnswersPanel } from './profile/answersPanel';
import { HistoryPanel } from './profile/historyPanel';
import { NotesPanel } from './profile/notesPanel';
import { RatingsPanel } from './profile/ratingsPanel';
import { RequestsPanel } from './profile/requestsPanel';
import { ResumePanel } from './profile/resumePanel';
import { RulePanel } from './profile/rulePanel';
import { SkillsPanel } from './profile/skillsPanel';
import { StepsPanel } from './profile/stepsPanel';
import { WarningsPanel } from './profile/warningsPanel';
import { WindowPanel } from './profile/windowPanel';

type InterviewSlots = {
  /** Creates the link of the voice interview. Shown while the interview is the person's current step. */
  invitation?: ReactNode;
  /** What came out of the voice interview. */
  interviewResults?: ReactNode;
};

export function ApplicationProfileSection({ applicationId, ...slots }: InterviewSlots & { applicationId: string }) {
  const application = useApplication(applicationId);
  return (
    <AsyncContent
      data={application.data}
      error={application.error}
      onRetry={() => void application.refetch()}
      loadingLabel="Loading the profile…"
    >
      {(data) => <Profile key={data.id} application={data} {...slots} />}
    </AsyncContent>
  );
}

const onError = (error: unknown) => notify.danger(errorText(error));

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
            {/* Before the first round there is nothing to report. */}
            {!isRemoved && application.attempts.length > 0 && (
              <Button
                variant="outline"
                nativeButton={false}
                render={<Link href={`/reports/${encodeURIComponent(application.id)}`} />}
              >
                <FileTextIcon aria-hidden />
                Read the report
              </Button>
            )}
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
          <StepsPanel application={application} />
          <SkillsPanel skills={application.skills} />
          {!isRemoved && (
            <>
              <RatingsPanel applicationId={application.id} />
              {interviewResults}
              <AnswersPanel application={application} />
              <WarningsPanel applicationId={application.id} canReview={can('candidates.review')} />
              <NotesPanel applicationId={application.id} />
            </>
          )}
          {canRead && (
            <>
              {!isRemoved && (
                <Panel aria-labelledby="messages-title">
                  <h2 id="messages-title">Emails to this person</h2>
                  <MessageList applicationId={application.id} />
                </Panel>
              )}
              <HistoryPanel applicationId={application.id} />
            </>
          )}
        </div>

        <aside aria-label="Actions" className="flex min-w-0 flex-col gap-4">
          <Can permissions={['reports.decide']}>
            <DecisionPanel key={application.version} application={application} />
          </Can>
          <Can permissions={['candidates.update']}>
            {!isRemoved && (
              <>
                <WindowPanel application={application} />
                {isCall(application.stage) && invitation}
                <PersonalLink applicationId={application.id} />
              </>
            )}
          </Can>
        </aside>
      </SplitLayout>
    </>
  );
}

function PersonalLink({ applicationId }: { applicationId: string }) {
  const id = useId();
  const create = usePersonalLink();

  return (
    <Panel aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>Personal link</h2>
      <p>The candidate opens their page with it and needs no account. It is not sent by email.</p>
      {create.data ? (
        <>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${id}-link`}>Link, works until {formatDay(create.data.expires_at)}</Label>
            <Input id={`${id}-link`} readOnly value={create.data.url} onFocus={(event) => event.target.select()} />
          </div>
          <Button type="button" variant="outline" onClick={() => void copyLink(create.data.url)}>
            <CopyIcon aria-hidden />
            Copy link
          </Button>
        </>
      ) : (
        <Button type="button" disabled={create.isPending} onClick={() => create.mutate(applicationId, { onError })}>
          {create.isPending ? (
            <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />
          ) : (
            <LinkIcon aria-hidden />
          )}
          Create personal link
        </Button>
      )}
    </Panel>
  );
}
