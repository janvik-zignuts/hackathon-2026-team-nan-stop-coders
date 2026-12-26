'use client';

import { SparklesIcon } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import { AiWorkingArt } from '@/components/aiWorkingArt';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';

import { useAskAi } from '../../api/campaignCache';
import { useFollowAi } from '../../api/hooks/useRounds';
import { getErrorText } from '../../display';
import type { AiJob } from '../../types';
import { ProblemNotice } from './setupParts';

export const isWorking = (job: AiJob | null) => job?.status === 'queued' || job?.status === 'running';

type AiGateProps = { campaignId: string; job: AiJob | null; title: string; children: ReactNode };

/** AI replaces what is there, so it is not shown while AI works. */
export function AiGate({ campaignId, job, title, children }: AiGateProps) {
  const follow = useFollowAi(campaignId, job && isWorking(job) ? job.id : null);
  if (!isWorking(job)) return children;

  const hasStopped = !follow.isFetching;
  const text = hasStopped
    ? 'This takes longer than usual. It goes on in the background, so you can also come back later.'
    : 'This can take a minute or two.';
  return (
    <div role="status" className="flex flex-col items-center gap-4 rounded-xl border px-6 py-12 text-center">
      <AiWorkingArt isMoving={!hasStopped} />
      <div className="max-w-md space-y-1">
        <h2 id="setup-step-title" tabIndex={-1} className="outline-none">
          {title}
        </h2>
        <p className="text-muted-foreground">{follow.error ? getErrorText(follow.error) : text}</p>
      </div>
      {hasStopped && (
        <Button type="button" variant="outline" onClick={() => void follow.refetch()}>
          Check again
        </Button>
      )}
    </div>
  );
}

type AskAiProps = {
  campaignId: string;
  title: string;
  children: ReactNode;
  /** What a person can choose before asking, under the text. */
  options?: ReactNode;
  label: string;
  ask: (replaceEdits: boolean) => Promise<unknown>;
  /** Something is there already, so asking is not the main thing to do. */
  isAgain: boolean;
  /** What a person loses when AI replaces their changes. */
  loses: string;
  /** The last time AI did this. */
  job: AiJob | null;
};

/** Offers the work to AI. When a person changed something, the API refuses once and we ask first. */
export function AskAi({ campaignId, title, children, options, label, ask, isAgain, loses, job }: AskAiProps) {
  const request = useAskAi(campaignId, ask);
  const [isAsking, setIsAsking] = useState(false);

  const send = (replaceEdits: boolean) =>
    request.mutate(replaceEdits, {
      onSuccess: () => setIsAsking(false),
      onError: (error) => setIsAsking(error instanceof ApiError && error.data.needs_confirmation === true),
    });

  return (
    <Panel tone={isAgain ? 'muted' : 'sun'} as="div">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0 flex-1 basis-72 space-y-1">
          <h3>{title}</h3>
          <p>{children}</p>
        </div>
        <Button
          type="button"
          variant={isAgain ? 'outline' : 'default'}
          disabled={request.isPending}
          aria-busy={request.isPending}
          onClick={() => send(false)}
        >
          <SparklesIcon aria-hidden />
          {request.isPending ? 'Asking AI…' : label}
        </Button>
      </div>
      {options}
      {request.error && !isAsking && <ProblemNotice>{getErrorText(request.error)}</ProblemNotice>}
      {!request.error && job?.status === 'failed' && (
        <ProblemNotice>
          {job.error_code === 'setup_changed'
            ? 'Someone changed this opening while AI was working, so nothing was replaced. Please try again.'
            : 'AI could not finish last time. Nothing was changed. Try again, or fill it in yourself.'}
        </ProblemNotice>
      )}
      <ConfirmDialog
        open={isAsking}
        onOpenChange={setIsAsking}
        title="Replace your own changes?"
        description={loses}
        confirmLabel="Replace them"
        isConfirming={request.isPending}
        onConfirm={() => send(true)}
      />
    </Panel>
  );
}
