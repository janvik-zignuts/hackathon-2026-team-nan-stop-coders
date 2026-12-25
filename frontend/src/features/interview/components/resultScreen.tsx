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

/** How the candidate left. `null` when the interview ended in another way. */
type LeaveCause = 'too_often' | 'by_choice' | 'connection';

function getLeaveCause({ session_id: id, end_reason: reason }: SessionState): LeaveCause | null {
  // These endings are not about leaving, also when they left too often before.
  if (reason === 'completed' || reason === 'time_up') return null;
  // Checked first: the page ends it as if the candidate had asked for it.
  if (id && hasLeftTooOften(id)) return 'too_often';
  if (reason === 'candidate_ended') return 'by_choice';
  // A lost connection and a closed page look the same to the server.
  return reason === 'candidate_left' ? 'connection' : null;
}

const LEAVE_TEXT: Record<LeaveCause, { title: string; text: string }> = {
  too_often: {
    title: 'Your interview was ended automatically',
    text: 'You left the interview page more than once, so it closed by itself. This can also happen by mistake, for example when you switch to another tab or window.',
  },
  by_choice: {
    title: 'You left the interview',
    text: 'You ended the interview yourself.',
  },
  connection: {
    title: 'You were disconnected from the interview',
    text: 'Your connection was lost or the page was closed, and you did not come back in time.',
  },
};

function getStopText(session: SessionState): { title: string; text: string } {
  if (session.status === 'no_show') {
    return { title: 'Your interview did not start', text: 'We did not see you in the interview room in time.' };
  }
  const cause = getLeaveCause(session);
  if (cause) return { title: LEAVE_TEXT[cause].title, text: `${LEAVE_TEXT[cause].text} What you said so far is kept.` };
  if (session.end_reason === 'pause_limit' || session.end_reason === 'candidate_paused') {
    return { title: 'Your interview has ended', text: 'It ended during a pause. What you said so far is kept.' };
  }
  return {
    title: 'Your interview stopped early',
    text: 'What you said so far is kept. The stop itself is not counted against you.',
  };
}

function Stopped({ company, session }: { company: string; session: SessionState }) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  return (
    <MessageScreen titleRef={titleRef} icon={<TriangleAlertIcon />} {...getStopText(session)}>
      <HrSteps company={company} session={session} />
      <p>You can close this page.</p>
    </MessageScreen>
  );
}

/** Tells people whose interview ended early that they hear from the company next. */
function HrSteps({ company, session }: { company: string; session: SessionState }) {
  const cause = getLeaveCause(session);
  const canBeMistake = cause === 'too_often' || cause === 'connection';
  return (
    <NextSteps>
      The HR team at {company} {session.status !== 'no_show' && 'will review your interview. They '}
      will contact you about the next step, at the email on your application.
      {canBeMistake && ' If you left by mistake, tell them what happened.'}
    </NextSteps>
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

/** Why the interview ended before its last question, when the candidate left. */
function LeaveNote({ session }: { session: SessionState }) {
  const cause = getLeaveCause(session);
  if (!cause) return null;
  return <p className="rounded-lg bg-warning px-4 py-3 text-warning-foreground">{LEAVE_TEXT[cause].text}</p>;
}

function Saved({ info, session }: { info: InterviewInfo; session: SessionState }) {
  const endReason = session.end_reason;
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  const text = `Your answers are saved and sent to ${info.company}. You can close this page.`;
  const nextSteps = getLeaveCause(session) ? (
    <HrSteps company={info.company} session={session} />
  ) : (
    <NextSteps>{info.next_steps}</NextSteps>
  );

  if (endReason === 'abusive') {
    return (
      <MessageScreen titleRef={titleRef} icon={<CircleCheckIcon />} title="Your interview has ended" text={text}>
        <LeaveNote session={session} />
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
      <LeaveNote session={session} />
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
