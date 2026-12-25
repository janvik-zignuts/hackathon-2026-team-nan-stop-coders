'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { CircleCheckIcon, CircleIcon } from 'lucide-react';
import Link from 'next/link';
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
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { formatDateTime } from '@/lib/formatDate';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useAcceptDataNotice } from '../api/hooks/useAcceptDataNotice';
import { useRequestDeletion } from '../api/hooks/useRequestDeletion';
import { useAskNewTime } from '../api/hooks/useAskNewTime';
import { useCandidatePage } from '../api/hooks/useCandidatePage';
import { useSignOut } from '../api/hooks/useSignOut';
import { lastSlug } from '../lastSlug';
import { newTimeSchema, type NewTimeInput } from '../schema';
import type { CandidatePage } from '../types';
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

const STEP_STATES = { waiting: 'Not open yet', open: 'Open', in_progress: 'Started', done: 'Done' };

type MineProps = { page: CandidatePage; isSigningOut: boolean; onSignOut: () => void };

function Mine({ page, isSigningOut, onSignOut }: MineProps) {
  const accept = useAcceptDataNotice();
  const deletion = useRequestDeletion();
  const [isConfirming, setIsConfirming] = useState(false);
  const { next_step: next, data_notice: notice } = page;
  // The start page and the running step. The other buttons of the server have their own place below.
  const stepLink = next.code.endsWith('_in_progress')
    ? next.attempt_id && `/candidate/attempts/${next.attempt_id}`
    : (next.code === 'test_open' || next.code === 'interview_open') &&
      next.step_id &&
      `/candidate/steps/${next.step_id}`;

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

      {(stepLink || next.meeting_url || next.closes_at || next.can_ask_for_time) && (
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
          {stepLink &&
            (page.must_accept_data_notice ? (
              <p>Read and accept the text above first. Then you can start.</p>
            ) : (
              <Button className="self-start max-sm:w-full" nativeButton={false} render={<Link href={stepLink} />}>
                {next.button ?? 'Continue'}
              </Button>
            ))}
          {next.can_ask_for_time &&
            (next.time_requested ? <p>You asked for a new time. The team will answer.</p> : <NewTimeForm />)}
        </Panel>
      )}

      {page.progress.length > 0 && (
        <Panel>
          <h2>Your steps</h2>
          <ol className="flex flex-col gap-3">
            {page.progress.map((step) => {
              const Icon = step.state === 'done' ? CircleCheckIcon : CircleIcon;
              return (
                <li key={step.step_id} className="flex items-center gap-3">
                  <Icon aria-hidden className="size-6 shrink-0 text-primary" />
                  <span className="min-w-0 flex-1">
                    {step.kind === 'test' ? 'Test' : 'AI interview'}, {step.minutes} min
                  </span>
                  <strong>{STEP_STATES[step.state]}</strong>
                </li>
              );
            })}
          </ol>
        </Panel>
      )}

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
