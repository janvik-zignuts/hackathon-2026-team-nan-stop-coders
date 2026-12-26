'use client';

import { CircleCheckIcon, ClockIcon, LoaderCircleIcon, TriangleAlertIcon } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { hasLeftTooOften } from '@/lib/hooks/useLeaveLimit';

import { useInterviewSession } from '../api/hooks/useInterviewSession';
import { formatMoment, getCallWord, type CallWord } from '../format';
import { hasRunOutOfTime } from '../room/useTimeUp';
import type { InterviewInfo, SessionState } from '../types';
import { useFocusOnMount } from '../useFocusOnMount';
import { CelebrationArt } from './interviewArt';
import { MessageScreen } from './messageScreen';

const SLOW_AFTER_MS = 60_000;

/** After the call. It says "saved" only when the server says so. */
export function ResultScreen({ info }: { info: InterviewInfo }) {
  const { data: session, error, refetch, isFetchedAfterMount } = useInterviewSession({ untilSaved: true });
  const call = getCallWord(info);

  // "Never joined" can be an old answer, from before they joined in another tab.
  if (!session || (session.status === null && !isFetchedAfterMount)) {
    if (error) return <CheckFailed call={call} onRetry={() => void refetch()} />;
    return (
      <MessageScreen
        role="status"
        isWaiting
        icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
        title={`Checking your ${call}…`}
        text="This takes a moment."
      />
    );
  }
  // Checked first: the team can count the answers of an interview that broke off.
  if (session.is_saved) return <Saved info={info} session={session} />;
  if (info.state === 'stopped' || session.status === 'failed' || session.status === 'no_show') {
    return <Stopped call={call} company={info.company} session={session} />;
  }
  if (info.state === 'finished' && session.status === null) return <NeverStarted info={info} />;
  return <Saving info={info} isTimeUp={isTimeUp(session)} onCheck={refetch} />;
}

function CheckFailed({ call, onRetry }: { call: CallWord; onRetry: () => void }) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  return (
    <MessageScreen
      titleRef={titleRef}
      icon={<TriangleAlertIcon />}
      title={`We could not check your ${call}`}
      text={`Check your connection and try again. This does not change your ${call}.`}
    >
      <Button type="button" onClick={onRetry}>
        Try again
      </Button>
    </MessageScreen>
  );
}

/** The page ends a discussion that goes on after its time. The server then stores it as the candidate's wish. */
const isTimeUp = ({ session_id: id, end_reason: reason }: SessionState) =>
  reason === 'time_up' || (id !== null && hasRunOutOfTime(id));

const getTimeUpTitle = (call: CallWord) => `Your ${call} time is finished`;

/** How the candidate left. `null` when the call ended in another way. */
type LeaveCause = 'too_often' | 'by_choice' | 'connection';

function getLeaveCause(session: SessionState): LeaveCause | null {
  const { session_id: id, end_reason: reason } = session;
  // These endings are not about leaving, also when they left too often before.
  if (reason === 'completed' || isTimeUp(session)) return null;
  // Checked first: the page ends it as if the candidate had asked for it.
  if (id && hasLeftTooOften(id)) return 'too_often';
  if (reason === 'candidate_ended') return 'by_choice';
  // A lost connection and a closed page look the same to the server.
  return reason === 'candidate_left' ? 'connection' : null;
}

const getLeaveText = (call: CallWord): Record<LeaveCause, { title: string; text: string }> => ({
  too_often: {
    title: `Your ${call} was ended automatically`,
    text: `You left the ${call} page more than once, so it closed by itself. This can also happen by mistake, for example when you switch to another tab or window.`,
  },
  by_choice: {
    title: `You left the ${call}`,
    text: `You ended the ${call} yourself.`,
  },
  connection: {
    title: `You were disconnected from the ${call}`,
    text: 'Your connection was lost or the page was closed, and you did not come back in time.',
  },
});

function getStopText(session: SessionState, call: CallWord): { title: string; text: string } {
  if (session.status === 'no_show') {
    return { title: `Your ${call} did not start`, text: `We did not see you in the ${call} room in time.` };
  }
  if (isTimeUp(session)) return { title: getTimeUpTitle(call), text: 'What you said is kept.' };
  const cause = getLeaveCause(session);
  if (cause) {
    const { title, text } = getLeaveText(call)[cause];
    return { title, text: `${text} What you said so far is kept.` };
  }
  if (session.end_reason === 'pause_limit' || session.end_reason === 'candidate_paused') {
    return { title: `Your ${call} has ended`, text: 'It ended during a pause. What you said so far is kept.' };
  }
  return {
    title: `Your ${call} stopped early`,
    text: 'What you said so far is kept. The stop itself is not counted against you.',
  };
}

type EndedProps = { call: CallWord; company: string; session: SessionState };

function Stopped({ call, company, session }: EndedProps) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  return (
    <MessageScreen titleRef={titleRef} icon={<TriangleAlertIcon />} {...getStopText(session, call)}>
      <HrSteps call={call} company={company} session={session} />
      <p>You can close this page.</p>
    </MessageScreen>
  );
}

/** Tells people whose call ended early that they hear from the company next. */
function HrSteps({ call, company, session }: EndedProps) {
  const cause = getLeaveCause(session);
  const canBeMistake = cause === 'too_often' || cause === 'connection';
  return (
    <NextSteps>
      The HR team at {company} {session.status !== 'no_show' && `will review your ${call}. They `}
      will get back to you about the next step, at the email on your application.
      {canBeMistake && ' If you left by mistake, tell them what happened.'}
    </NextSteps>
  );
}

function NeverStarted({ info }: { info: InterviewInfo }) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  const call = getCallWord(info);
  return (
    <MessageScreen
      titleRef={titleRef}
      icon={<ClockIcon />}
      title={`The time of the ${call} is over`}
      text={`You could start until ${formatMoment(info.ends_at, info.time_zone)}. If you still want to do this ${call}, please contact ${info.company}.`}
    />
  );
}

type SavingProps = { info: InterviewInfo; isTimeUp: boolean; onCheck: () => Promise<unknown> };

function Saving({ info, isTimeUp, onCheck }: SavingProps) {
  const call = getCallWord(info);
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

  const getTitle = () => {
    if (isTimeUp) return getTimeUpTitle(call);
    return call === 'interview' ? 'Sending your answers…' : 'Saving your discussion…';
  };
  const thanks = isTimeUp
    ? `Thank you, ${info.first_name}. The HR team at ${info.company} will get back to you. We are saving what you said, so keep this page open for a moment.`
    : `Thank you, ${info.first_name}. Keep this page open for a moment.`;

  return (
    <MessageScreen
      role="status"
      isWaiting
      icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
      title={getTitle()}
      text={
        isSlow
          ? 'This takes longer than usual. What you said is kept on our server. You can check again, or close this page and come back later with the same link.'
          : thanks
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

function getSavedTitle(session: SessionState, firstName: string, call: CallWord): string {
  if (isTimeUp(session)) return getTimeUpTitle(call);
  if (session.end_reason === 'completed') return `Well done, ${firstName}. That is everything`;
  return `Thank you, ${firstName}. Your ${call} has ended`;
}

/** Why the call ended early, when the candidate left. */
function LeaveNote({ call, session }: { call: CallWord; session: SessionState }) {
  const cause = getLeaveCause(session);
  if (!cause) return null;
  return <p className="rounded-lg bg-warning px-4 py-3 text-warning-foreground">{getLeaveText(call)[cause].text}</p>;
}

function Saved({ info, session }: { info: InterviewInfo; session: SessionState }) {
  const endReason = session.end_reason;
  const titleRef = useFocusOnMount<HTMLHeadingElement>();
  const call = getCallWord(info);
  const saved = call === 'interview' ? 'Your answers are' : 'What you said is';
  const text = `${saved} saved and sent to ${info.company}. You can close this page.`;
  const nextSteps =
    getLeaveCause(session) || isTimeUp(session) ? (
      <HrSteps call={call} company={info.company} session={session} />
    ) : (
      <NextSteps>{info.next_steps}</NextSteps>
    );

  if (endReason === 'abusive') {
    return (
      <MessageScreen titleRef={titleRef} icon={<CircleCheckIcon />} title={`Your ${call} has ended`} text={text}>
        <LeaveNote call={call} session={session} />
        {nextSteps}
      </MessageScreen>
    );
  }
  return (
    <div className="m-auto flex w-full max-w-178 flex-col items-center gap-7 text-center">
      <CelebrationArt />
      <div className="space-y-2">
        <h1 ref={titleRef} tabIndex={-1} className="wrap-anywhere outline-none">
          {getSavedTitle(session, info.first_name, call)}
        </h1>
        <p className="text-lg">{text}</p>
      </div>
      <LeaveNote call={call} session={session} />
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
