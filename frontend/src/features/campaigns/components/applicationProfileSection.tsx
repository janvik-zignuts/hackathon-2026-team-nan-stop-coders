'use client';

import { CopyIcon, FileTextIcon, LinkIcon, LoaderCircleIcon } from 'lucide-react';
import { useId } from 'react';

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
import { copyLink } from '@/lib/copyLink';
import { formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';

import { useApplication } from '../api/hooks/useApplication';
import { usePersonalLink } from '../api/hooks/usePersonalLink';
import { useResumeLink } from '../api/hooks/useResumeLink';
import { errorText, scoreText, sourceLabels, stepLabels } from '../display';
import type { ApplicationDetail } from '../types';
import { StageBadges } from './applicationList';
import { DecisionPanel } from './decisionPanel';

export function ApplicationProfileSection({ applicationId }: { applicationId: string }) {
  const application = useApplication(applicationId);
  return (
    <AsyncContent
      data={application.data}
      error={application.error}
      onRetry={() => void application.refetch()}
      loadingLabel="Loading the profile…"
    >
      {(data) => <Profile key={data.id} application={data} />}
    </AsyncContent>
  );
}

const onError = (error: unknown) => notify.danger(errorText(error));

function Profile({ application }: { application: ApplicationDetail }) {
  const { campaign_id: campaignId, rule } = application;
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
        backLink={{ href: `/campaigns/${campaignId}`, label: `Back to ${application.campaign_name}` }}
        actions={
          <>
            <Badge variant={isCampaign ? 'sun' : 'secondary'}>{isCampaign ? 'Campaign' : 'Normal'}</Badge>
            <StageBadges stage={application.stage} onHold={application.on_hold} />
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
      {application.withdrawn_at && <p>This person asked for their data to be removed.</p>}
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
            <ResumeButton applicationId={application.id} />
          </Panel>
          <Panel>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2>Who can apply</h2>
              <Badge variant={rule.result === 'met' ? 'success' : 'warning'}>
                {rule.result === 'met' ? 'Fits' : 'Check'}
              </Badge>
            </div>
            {rule.reasons.map((reason) => (
              <p key={reason.expected} className="wrap-break-word">
                {reason.expected}. Their answer: {reason.actual || 'not given'}.
              </p>
            ))}
            {rule.override_reason && <p>Accepted anyway: {rule.override_reason}</p>}
          </Panel>
          <Panel>
            <h2>Steps and score</h2>
            <p className="text-lg font-bold">{scoreText(application.score?.total, application.marks_hidden)}</p>
            <ul className="flex flex-col gap-2">
              {application.steps.map((step) => (
                <li key={step.step_id} className="flex flex-wrap justify-between gap-2 rounded-lg border p-3">
                  <span>
                    {stepLabels[step.kind]}, {step.minutes} min
                  </span>
                  <strong>
                    {step.left_out
                      ? 'Left out'
                      : !step.finished
                        ? 'Not finished'
                        : scoreText(step.score, application.marks_hidden)}
                    {step.below_pass_mark && ', below the pass mark'}
                  </strong>
                </li>
              ))}
            </ul>
            {application.warnings_to_check > 0 && <p>Warnings to check: {application.warnings_to_check}</p>}
          </Panel>
        </div>

        <aside aria-label="Actions" className="flex min-w-0 flex-col gap-4">
          <Can permissions={['reports.decide']}>
            <DecisionPanel key={application.version} application={application} />
          </Can>
          <Can permissions={['candidates.update']}>
            {!application.withdrawn_at && <PersonalLink applicationId={application.id} />}
          </Can>
        </aside>
      </SplitLayout>
    </>
  );
}

function ResumeButton({ applicationId }: { applicationId: string }) {
  // The link lasts a few minutes, so each press asks for a new one.
  const open = useResumeLink();
  const openResume = () => {
    // Opened at once: a tab opened after waiting is blocked as a pop-up.
    const tab = window.open('', '_blank');
    open.mutate(applicationId, {
      onSuccess: ({ url }) => {
        if (!tab) return void window.location.assign(url);
        tab.opener = null;
        tab.location.href = url;
      },
      onError: (error) => {
        tab?.close();
        onError(error);
      },
    });
  };

  return (
    <Button
      type="button"
      variant="outline"
      className="self-start max-sm:w-full"
      disabled={open.isPending}
      onClick={openResume}
    >
      <FileTextIcon aria-hidden />
      Open resume
    </Button>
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
