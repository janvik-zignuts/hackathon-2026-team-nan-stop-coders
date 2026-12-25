'use client';

import { CircleCheckIcon, ClockIcon, LoaderCircleIcon, TriangleAlertIcon } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { hasLeftTooOften } from '@/lib/hooks/useLeaveLimit';

import { useInterviewSession } from '../api/hooks/useInterviewSession';
import { formatMoment } from '../format';
import type { InterviewInfo, SessionState } from '../types';
import { useFocusOnMount } from '../useFocusOnMount';
import { CelebrationArt } from './interviewArt';
import { MessageScreen } from './messageScreen';

const SLOW_AFTER_MS = 60_000;

/** After the call. It says "saved" only when the server says so. */
export function ResultScreen({ info }: { info: InterviewInfo }) {
  const { data: session, error, refetch, isFetchedAfterMount } = useInterviewSession({ untilSaved: true });

  // "Never joined" can be an old answer, from before they joined in another tab.
  if (!session || (session.status === null && !isFetchedAfterMount)) {
    if (error) return <CheckFailed onRetry={() => void refetch()} />;
    return (
      <MessageScreen
        role="status"
        isWaiting
        icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
        title="Checking your interview…"
        text="This takes a moment."
      />
    );
  }
  // Checked first: the team can count the answers of an interview that broke off.
  if (session.is_saved) return <Saved info={info} session={session} />;
  if (info.state === 'stopped' || session.status === 'failed' || session.status === 'no_show') {
    return <Stopped company={info.company} session={session} />;
  }
  if (info.state === 'finished' && session.status === null) return <NeverStarted info={info} />;
  return <Saving firstName={info.first_name} onCheck={refetch} />;
}

function CheckFailed({ onRetry }: { onRetry: () => void }) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  return (
    <MessageScreen
      titleRef={titleRef}
      icon={<TriangleAlertIcon />}
      title="We could not check your interview"
      text="Check your connection and try again. This does not change your interview."
    >
      <Button type="button" onClick={onRetry}>
        Try again
      </Button>
    </MessageScreen>
  );
}

function getStopText({ status, end_reason: reason }: SessionState, company: string): { title: string; text: string } {
  const next = `${company} will tell you what happens next.`;
  if (status === 'no_show') return { title: 'Your interview did not start', text: next };
  if (reason === 'candidate_left') {
    return {
      title: 'Your interview has ended',
      text: `The connection to the room was closed. What you said so far is kept. ${next}`,
    };
  }
  if (reason === 'pause_limit' || reason === 'candidate_paused') {
    return {
      title: 'Your interview has ended',
      text: `It ended during a pause. What you said so far is kept. ${next}`,
    };
  }
  return {
    title: 'Your interview stopped early',
    text: `What you said so far is kept. ${next} The stop itself is not counted against you.`,
  };
}

function Stopped({ company, session }: { company: string; session: SessionState }) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  return (
    <MessageScreen titleRef={titleRef} icon={<TriangleAlertIcon />} {...getStopText(session, company)}>
      <LeftTooOften sessionId={session.session_id} />
    </MessageScreen>
  );
}

function NeverStarted({ info }: { info: InterviewInfo }) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  return (
    <MessageScreen
      titleRef={titleRef}
      icon={<ClockIcon />}
      title="The interview time is over"
      text={`You could start until ${formatMoment(info.ends_at, info.time_zone)}. If you still want to do this interview, please contact ${info.company}.`}
    />
  );
}

function Saving({ firstName, onCheck }: { firstName: string; onCheck: () => Promise<unknown> }) {
  const [isSlow, setIsSlow] = useState(false);
  const [isChecking, setIsChecking] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  const check = async () => {
    if (isChecking) return;
    setIsChecking(true);
    await onCheck();
    setIsChecking(false);
  };

  return (
    <MessageScreen
      role="status"
      isWaiting
      icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
      title="Sending your answers…"
      text={
        isSlow
          ? 'This takes longer than usual. Your answers are kept on our server. You can check again, or close this page and come back later with the same link.'
          : `Thank you, ${firstName}. Keep this page open for a moment.`
      }
    >
      {isSlow && (
        <Button
          type="button"
          variant="outline"
          focusableWhenDisabled
          disabled={isChecking}
          aria-busy={isChecking}
          onClick={() => void check()}
        >
          {isChecking ? 'Checking…' : 'Check again'}
        </Button>
      )}
    </MessageScreen>
  );
}

function getSavedTitle(endReason: string | null, firstName: string): string {
  switch (endReason) {
    case 'completed':
      return `Well done, ${firstName}. That is everything`;
    case 'time_up':
      return `Well done, ${firstName}. The time is up`;
    default:
      return `Thank you, ${firstName}. Your interview has ended`;
  }
}

/** Why the page ended the interview by itself. */
function LeftTooOften({ sessionId }: { sessionId: string | null }) {
  if (!sessionId || !hasLeftTooOften(sessionId)) return null;
  return (
    <p className="rounded-lg bg-warning px-4 py-3 text-warning-foreground">
      You left the interview more than once, so it was ended for you.
    </p>
  );
}

function Saved({ info, session }: { info: InterviewInfo; session: SessionState }) {
  const endReason = session.end_reason;
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  const text = `Your answers are saved and sent to ${info.company}. You can close this page.`;
  const nextSteps = <NextSteps>{info.next_steps}</NextSteps>;

  if (endReason === 'abusive') {
    return (
      <MessageScreen titleRef={titleRef} icon={<CircleCheckIcon />} title="Your interview has ended" text={text}>
        <LeftTooOften sessionId={session.session_id} />
        {nextSteps}
      </MessageScreen>
    );
  }
  return (
    <div className="m-auto flex w-full max-w-178 flex-col items-center gap-7 text-center">
      <CelebrationArt />
      <div className="space-y-2">
        <h1 ref={titleRef} tabIndex={-1} className="wrap-anywhere outline-none">
          {getSavedTitle(endReason, info.first_name)}
        </h1>
        <p className="text-lg">{text}</p>
      </div>
      <LeftTooOften sessionId={session.session_id} />
      {nextSteps}
    </div>
  );
}

function NextSteps({ children }: { children: ReactNode }) {
  return (
    <Panel tone="muted" className="w-full text-left">
      <h2>What happens next</h2>
      <p>{children}</p>
    </Panel>
  );
}
