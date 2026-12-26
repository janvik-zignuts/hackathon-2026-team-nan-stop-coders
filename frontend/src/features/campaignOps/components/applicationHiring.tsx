'use client';

import { CopyIcon, FileTextIcon, LinkIcon, LoaderCircleIcon } from 'lucide-react';
import Link from 'next/link';
import { useId, type ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { copyLink } from '@/lib/copyLink';
import { formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';
import { usePermissions } from '@/lib/rbac/usePermissions';
import { isCall, stepWords } from '@/lib/roundKind';

import { useApplication } from '../api/hooks/useApplication';
import { usePersonalLink } from '../api/hooks/usePersonalLink';
import { errorText } from '../display';
import type { ApplicationDetail } from '../types';
import { decisionAction, DecisionPanel } from './decisionPanel';
import { MessageList } from './messageList';
import { AnswersPanel } from './profile/answersPanel';
import { HistoryPanel } from './profile/historyPanel';
import { NotesPanel } from './profile/notesPanel';
import { RatingsPanel } from './profile/ratingsPanel';
import { RequestsPanel } from './profile/requestsPanel';
import { SkillsPanel } from './profile/skillsPanel';
import { StepsPanel } from './profile/stepsPanel';
import { WarningsPanel } from './profile/warningsPanel';
import { WindowPanel } from './profile/windowPanel';

export type InterviewSlots = {
  /** The link of the interview or the group discussion. Shown while that is the person's current step. */
  invitation?: ReactNode;
  /** What came out of the interview. */
  interviewResults?: ReactNode;
};

type HiringProps = { application: ApplicationDetail };

/** The side column: what the team can do next with this person. */
export function ApplicationActions({ application, invitation }: HiringProps & Pick<InterviewSlots, 'invitation'>) {
  return (
    <aside aria-label="Actions" className="flex min-w-0 flex-col gap-4">
      <Can permissions={['reports.decide']}>
        <DecisionPanel key={application.version} application={application} />
      </Can>
      <Can permissions={['candidates.update']}>
        {!application.withdrawn_at && (
          <>
            <WindowPanel application={application} />
            {isCall(application.stage) ? invitation : <InterviewAhead application={application} />}
            <PersonalLink applicationId={application.id} />
          </>
        )}
      </Can>
    </aside>
  );
}

/** Says where the link will be, for someone who still has an interview or a group discussion before them. */
function InterviewAhead({ application }: HiringProps) {
  const { stage, steps, attempts, allowed } = application;
  const id = useId();
  const isDecided = stage === 'selected' || stage === 'rejected';
  const opens = allowed.next_step;
  // From the round that opens next, so an interview that the person was moved past does not count
  const ahead = opens
    ? steps.slice(
        Math.max(
          0,
          steps.findIndex(({ step_id }) => step_id === opens.id),
        ),
      )
    : [];
  const next = ahead.find(
    ({ step_id, kind, left_out }) =>
      isCall(kind) && !left_out && !attempts.some((attempt) => attempt.step_id === step_id),
  );
  if (isDecided || !opens || !next) return null;
  const isDiscussion = next.kind === 'group_discussion';
  const word = isDiscussion ? 'discussion' : 'interview';
  return (
    <Panel aria-labelledby={id}>
      <h2 id={id}>{isDiscussion ? 'Group discussion' : 'Interview'}</h2>
      <p>
        The {word} link shows here when this person is in the {word} round and has a time for it.
      </p>
      <p>
        {opens.id === next.step_id
          ? `Choose “${decisionAction('move_forward', application)}” and pick a time.`
          : `The next round is the ${stepWords[opens.kind]}. The ${word} comes later.`}
      </p>
    </Panel>
  );
}

/** How the person did in the rounds, and what the team wrote about them. */
export function ApplicationProgress({
  application,
  interviewResults,
}: HiringProps & Pick<InterviewSlots, 'interviewResults'>) {
  const { can } = usePermissions();
  const isRemoved = !!application.withdrawn_at;
  return (
    <>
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
      {/* The whole team sees more than an interviewer, who has only `candidates.review`. */}
      {can('candidates.read') && (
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
    </>
  );
}

/** Before the first round there is nothing to report. */
export function ReportButton({
  application: { id, attempts, withdrawn_at },
  className,
}: HiringProps & { className?: string }) {
  if (withdrawn_at || !attempts.length) return null;
  return (
    <Button
      variant="outline"
      className={className}
      nativeButton={false}
      render={<Link href={`/reports/${encodeURIComponent(id)}`} />}
    >
      <FileTextIcon aria-hidden />
      Read the report
    </Button>
  );
}

type SectionProps = InterviewSlots & { applicationId: string };

/** `ApplicationActions` for the page of someone who was added to an opening, without a campaign. */
export function HiringActionsSection({ applicationId, invitation }: Omit<SectionProps, 'interviewResults'>) {
  const application = useApplication(applicationId);
  return (
    <AsyncContent
      data={application.data}
      error={application.error}
      onRetry={() => void application.refetch()}
      loadingLabel="Loading the next steps…"
    >
      {(data) => <ApplicationActions application={data} invitation={invitation} />}
    </AsyncContent>
  );
}

/** `ApplicationProgress` for the same page. */
export function HiringProgressSection({ applicationId, interviewResults }: Omit<SectionProps, 'invitation'>) {
  const application = useApplication(applicationId);
  return (
    <AsyncContent
      data={application.data}
      error={application.error}
      onRetry={() => void application.refetch()}
      loadingLabel="Loading the rounds…"
    >
      {(data) => (
        <>
          <ReportButton application={data} className="self-start" />
          <RequestsPanel application={data} />
          <ApplicationProgress application={data} interviewResults={interviewResults} />
        </>
      )}
    </AsyncContent>
  );
}

const onError = (error: unknown) => notify.danger(errorText(error));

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
