'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { CheckIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Panel } from '@/components/panel';
import { PublicPage } from '@/components/publicPage';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { formatDateTime } from '@/lib/formatDate';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';
import { stepLabels } from '@/lib/roundKind';
import { cn } from '@/lib/utils';

import { useAcceptDataNotice } from '../api/hooks/useAcceptDataNotice';
import { useRequestDeletion } from '../api/hooks/useRequestDeletion';
import { useAskNewTime } from '../api/hooks/useAskNewTime';
import { useCandidatePage } from '../api/hooks/useCandidatePage';
import { useOpenCall } from '../api/hooks/useOpenCall';
import { useSignOut } from '../api/hooks/useSignOut';
import { lastSlug } from '../lastSlug';
import { newTimeSchema, type NewTimeInput } from '../schema';
import type { CandidatePage, NextStepCode } from '../types';
import { HelpPanel } from './helpPanel';
import { NoticeText } from './noticeText';
import { SendLinkForm } from './sendLinkForm';

const onError = (error: unknown) =>
  notify.danger(error instanceof ApiError ? error.message : 'Something went wrong. Please try again.');

export function CandidatePageSection() {
  const page = useCandidatePage();
  // Held here, so it outlives the page it removes.
  const signOut = useSignOut();
  const isSignedOut = signOut.isSuccess;
  const needsLink = isSignedOut || (page.error instanceof ApiError && page.error.status === 401);

  return (
    <PublicPage context={needsLink ? 'Your application' : (page.data?.organisation_name ?? 'Your application')}>
      {needsLink ? (
        <SignedOut wasSignedOut={isSignedOut} />
      ) : (
        <AsyncContent
          data={page.data}
          error={page.error}
          onRetry={() => void page.refetch()}
          loadingLabel="Loading your application…"
        >
          {(data) => (
            <Mine
              page={data}
              isSigningOut={signOut.isPending}
              onSignOut={() => signOut.mutate(undefined, { onError })}
            />
          )}
        </AsyncContent>
      )}
    </PublicPage>
  );
}

function SignedOut({ wasSignedOut }: { wasSignedOut: boolean }) {
  // Only in the browser: this renders after a request, never on the server.
  const slug = lastSlug();
  return (
    <Panel tone="muted">
      <h1>{wasSignedOut ? 'You signed out' : 'Open your personal link'}</h1>
      <p>Your page opens from the personal link in your email.</p>
      {slug ? (
        <SendLinkForm slug={slug} />
      ) : (
        <p>Lost it? Choose &quot;Send my link&quot; on the page you applied on.</p>
      )}
    </Panel>
  );
}

/** The next step is one of these when its start page can be opened. */
const OPEN_CODES: readonly NextStepCode[] = ['test_open', 'interview_open', 'work_task_open'];
const RUNNING_CODES: readonly NextStepCode[] = ['test_in_progress', 'interview_in_progress', 'work_task_in_progress'];

/** A group discussion is always a live call on the interview page. An interview can also be in writing, on this page. */
const DISCUSSION_CODES: readonly NextStepCode[] = ['discussion_open', 'discussion_in_progress'];
const INTERVIEW_CODES: readonly NextStepCode[] = ['interview_open', 'interview_in_progress'];

const isOpenCall = ({ code, interview_mode }: CandidatePage['next_step']) =>
  DISCUSSION_CODES.includes(code) || (INTERVIEW_CODES.includes(code) && interview_mode === 'voice');

type MineProps = { page: CandidatePage; isSigningOut: boolean; onSignOut: () => void };

function Mine({ page, isSigningOut, onSignOut }: MineProps) {
  const accept = useAcceptDataNotice();
  const deletion = useRequestDeletion();
  const [isConfirming, setIsConfirming] = useState(false);
  const { next_step: next, data_notice: notice } = page;
  // The start page and the running step. The other buttons of the server have their own place below.
  const stepLink = RUNNING_CODES.includes(next.code)
    ? next.attempt_id && `/candidate/attempts/${next.attempt_id}`
    : OPEN_CODES.includes(next.code) && next.step_id && `/candidate/steps/${next.step_id}`;
  const isCallOpen = isOpenCall(next);

  return (
    <>
      <div className="flex flex-col gap-2">
        <p>
          Hello {page.first_name}. {page.job_name}, {page.campaign_name}.
        </p>
        <h1 className="wrap-break-word">{next.heading}</h1>
        <p className="text-lg wrap-break-word whitespace-pre-line">{next.text}</p>
      </div>

      {page.must_accept_data_notice && notice && (
        <Panel tone="sun">
          <h2>Before you go on</h2>
          <NoticeText notice={notice} />
          <Button
            type="button"
            className="self-start max-sm:w-full"
            disabled={accept.isPending}
            onClick={() => accept.mutate(undefined, { onError })}
          >
            I have read this and agree
          </Button>
        </Panel>
      )}

      {(stepLink || isCallOpen || next.meeting_url || next.closes_at || next.can_ask_for_time) && (
        <Panel tone="mint">
          {next.opens_at && next.closes_at && (
            <p>
              Open from <strong>{formatDateTime(next.opens_at, next.time_zone)}</strong> until{' '}
              <strong>{formatDateTime(next.closes_at, next.time_zone)}</strong>. On this computer&apos;s clock that is{' '}
              {formatDateTime(next.opens_at)} until {formatDateTime(next.closes_at)}.
            </p>
          )}
          {next.meeting_url && (
            <Button
              className="self-start max-sm:w-full"
              nativeButton={false}
              render={<a href={next.meeting_url} target="_blank" rel="noreferrer" />}
            >
              Join the meeting
            </Button>
          )}
          {(stepLink || isCallOpen) &&
            (page.must_accept_data_notice ? (
              <p>Read and accept the text above first. Then you can start.</p>
            ) : isCallOpen ? (
              <JoinCallButton label={next.button ?? 'Continue'} />
            ) : (
              stepLink && (
                <Button className="self-start max-sm:w-full" nativeButton={false} render={<Link href={stepLink} />}>
                  {next.button ?? 'Continue'}
                </Button>
              )
            ))}
          {next.can_ask_for_time &&
            (next.time_requested ? <p>You asked for a new time. The team will answer.</p> : <NewTimeForm />)}
        </Panel>
      )}

      {page.progress.length > 0 && <Rounds rounds={page.progress} />}

      {!['selected', 'rejected', 'campaign_closed'].includes(next.code) && <HelpPanel page={page} />}

      <Panel>
        <h2>Your data</h2>
        {page.deletion_requested ? (
          <p role="status">You asked for your data to be deleted. {page.organisation_name} will handle it.</p>
        ) : (
          <Button
            type="button"
            variant="outline"
            className="self-start max-sm:w-full"
            onClick={() => setIsConfirming(true)}
          >
            Ask to delete my data
          </Button>
        )}
        <Button
          type="button"
          variant="ghost"
          className="self-start max-sm:w-full"
          disabled={isSigningOut}
          onClick={onSignOut}
        >
          Sign out of this device
        </Button>
      </Panel>
      <ConfirmDialog
        open={isConfirming}
        onOpenChange={setIsConfirming}
        title="Ask to delete your data?"
        description="The team removes your application and it cannot be brought back."
        confirmLabel="Send request"
        isConfirming={deletion.isPending}
        onConfirm={() => deletion.mutate(undefined, { onError, onSettled: () => setIsConfirming(false) })}
      />
    </>
  );
}

function JoinCallButton({ label }: { label: string }) {
  const router = useRouter();
  const open = useOpenCall();
  return (
    <Button
      type="button"
      className="self-start max-sm:w-full"
      // Stays off after a success too, until the next page is there.
      disabled={open.isPending || open.isSuccess}
      aria-busy={open.isPending}
      onClick={() => open.mutate(undefined, { onSuccess: () => router.push('/interview'), onError })}
    >
      {label}
    </Button>
  );
}

/** Every round of the job, as the company set them up: any kind, in any order. */
function Rounds({ rounds }: { rounds: CandidatePage['progress'] }) {
  return (
    <Panel>
      <h2>Your rounds</h2>
      <ol>
        {rounds.map(({ step_id: id, kind, name, minutes, state }, index) => {
          const isDone = state === 'done';
          const isNow = state === 'open' || state === 'in_progress';
          return (
            <li
              key={id}
              aria-current={isNow ? 'step' : undefined}
              className={cn(
                'grid grid-cols-[2.75rem_minmax(0,1fr)] items-center gap-x-4 gap-y-2 border-b py-4 last:border-0 sm:grid-cols-[3rem_minmax(0,1fr)_auto]',
                isNow && 'rounded-xl border-0 bg-sun-soft px-4 text-sun-foreground',
              )}
            >
              <span
                className={cn(
                  'grid size-11 place-items-center rounded-full bg-muted text-lg font-bold tabular-nums sm:size-12',
                  isNow && 'bg-sun',
                  isDone && 'bg-primary text-primary-foreground',
                )}
              >
                {isDone ? <CheckIcon aria-hidden className="size-6" /> : index + 1}
              </span>
              <div className="min-w-0">
                <h3 className="wrap-break-word">{name || stepLabels[kind]}</h3>
                <p>
                  {stepLabels[kind]}, {minutes} min
                </p>
              </div>
              <Badge variant={isDone ? 'success' : isNow ? 'plain' : 'secondary'} className="max-sm:col-start-2">
                {isDone
                  ? 'Finished'
                  : state === 'in_progress'
                    ? 'Started'
                    : isNow
                      ? 'Open now'
                      : index
                        ? `Opens after round ${index}`
                        : 'Not open yet'}
              </Badge>
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}

function NewTimeForm() {
  const form = useForm<NewTimeInput>({
    resolver: zodResolver(newTimeSchema),
    mode: 'all',
    defaultValues: { text: '' },
  });
  const ask = useAskNewTime();

  const submit = async ({ text }: NewTimeInput) => {
    try {
      await ask.mutateAsync(text);
      notify.success('Sent.');
    } catch (error) {
      applyServerErrors(error, ['text'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <TextAreaField<NewTimeInput> name="text" label="Need another time? Say which times work." rows={3} />
            <FormError />
            <SubmitButton pendingLabel="Sending…" variant="outline" className="self-start max-sm:w-full">
              Ask for a new time
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
