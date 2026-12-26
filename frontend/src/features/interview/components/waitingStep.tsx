'use client';

import {
  AppWindowIcon,
  ArrowRightIcon,
  CircleAlertIcon,
  ClockIcon,
  LayersIcon,
  LoaderCircleIcon,
  MaximizeIcon,
  RotateCcwIcon,
  UserIcon,
  VolumeXIcon,
} from 'lucide-react';
import { useEffect, useEffectEvent, useState } from 'react';

import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import type { ApiError } from '@/lib/api/errors';

import { useFullScreen } from '@/lib/hooks/useScreenLock';

import { formatDuration, formatMoment, getCallWord } from '../format';
import { isReloadRefusal } from '../refusals';
import type { InterviewInfo, StepPosition } from '../types';
import { useClock } from '../useClock';
import { useFocusOnMount } from '../useFocusOnMount';
import { DiscussionLobby } from './discussionLobby';
import { InterviewersAtTable } from './interviewArt';
import { LobbyList } from './lobbyList';
import { StartDialog } from './startDialog';
import { StepFooter } from './stepFooter';
import { StepHero } from './stepHero';

const DAY_S = 24 * 60 * 60;
const ASK_EVERY_MS = 5000;
const TOO_MANY_WAIT_MS = 30_000;
const TIPS = [
  { icon: LayersIcon, text: 'Close other apps and tabs.' },
  { icon: VolumeXIcon, text: 'Put your phone on silent.' },
  { icon: UserIcon, text: 'Sit alone in a quiet room.' },
  { icon: MaximizeIcon, text: 'Stay in full screen. If you leave it, the call is hidden and we make a note.' },
  {
    icon: AppWindowIcon,
    text: 'Do not open another tab or window. You get one warning. The second time, the call ends and you cannot come back. Sharing your screen is fine.',
  },
];

type WaitingStepProps = {
  info: InterviewInfo;
  position: StepPosition;
  /** Difference between the clock of the server and of this computer. */
  clockOffsetMs: number;
  isJoining: boolean;
  /** Why the last try to enter failed. */
  refusal: ApiError | null;
  /** The browser did not open full screen, so the interview did not start. */
  isFullScreenRefused: boolean;
  onEnter: () => void;
  /** Goes back to the step before. */
  onTestAgain: () => void;
  onTimeReached: () => void;
};

type Stage = 'early' | 'waiting_room' | 'opening' | 'open' | 'running' | 'over';

function getStage({ state, starts_at, ends_at, waiting_room_at }: InterviewInfo, now: number): Stage {
  if (state === 'running') return 'running';
  if (state === 'open') return now < Date.parse(ends_at) ? 'open' : 'over';
  if (now >= Date.parse(starts_at)) return 'opening';
  return now >= Date.parse(waiting_room_at) ? 'waiting_room' : 'early';
}

function getText(stage: Stage, info: InterviewInfo): { title: string; text: string } {
  const startsAt = formatMoment(info.starts_at, info.time_zone);
  const call = getCallWord(info);
  switch (stage) {
    case 'early':
      return {
        title: 'You are early. Nice',
        text: `Your ${call} starts on ${startsAt}. You can close this page and come back with the same link.`,
      };
    case 'waiting_room':
      return {
        title: 'You are in the waiting room',
        text: `Your ${call} starts on ${startsAt}. Keep this page open. The button appears by itself.`,
      };
    case 'opening':
      return { title: 'The room opens in a moment', text: 'Take a breath. The button appears by itself.' };
    case 'open':
      return {
        title: 'The room is open',
        text: `Start any time until ${formatMoment(info.ends_at, info.time_zone)}. The time starts when the first ${call === 'interview' ? 'interviewer' : 'person'} speaks.`,
      };
    case 'running':
      return { title: `Your ${call} is waiting for you`, text: 'You go on where you stopped.' };
    case 'over':
      return { title: `The time of the ${call} is over`, text: `We are checking your ${call}.` };
  }
}

/** True for a while after a "too many requests", so that another try has a chance. */
function useCoolDown(refusal: ApiError | null): boolean {
  const [passed, setPassed] = useState<ApiError | null>(null);
  const isLimited = refusal?.status === 429;
  useEffect(() => {
    if (!isLimited) return;
    const timer = setTimeout(() => setPassed(refusal), TOO_MANY_WAIT_MS);
    return () => clearTimeout(timer);
  }, [isLimited, refusal]);
  return isLimited && passed !== refusal;
}

export function WaitingStep(props: WaitingStepProps) {
  const { info, position, clockOffsetMs, isJoining, refusal, isFullScreenRefused, onEnter, onTimeReached } = props;
  const now = useClock(clockOffsetMs);
  const isCoolingDown = useCoolDown(refusal);
  const headingRef = useFocusOnMount<HTMLHeadingElement>();
  const stage = getStage(info, now);
  const leftS = Math.ceil((Date.parse(info.starts_at) - now) / 1000);
  const { title, text } = getText(stage, info);
  const canEnter = stage === 'open' || stage === 'running';
  const isBlocked = isJoining || isCoolingDown;
  const [isAsking, setIsAsking] = useState(false);
  const hasFullScreen = useFullScreen() !== null;

  // The server decides when it opens and when it is over. The clock only says when to ask.
  const shouldAsk = stage === 'opening' || stage === 'over';
  const askServer = useEffectEvent(onTimeReached);
  useEffect(() => {
    if (!shouldAsk) return;
    askServer();
    const timer = setInterval(askServer, ASK_EVERY_MS);
    return () => clearInterval(timer);
  }, [shouldAsk]);

  const shownRefusal = canEnter && refusal && !isReloadRefusal(refusal) ? refusal : null;
  const enterLabel = shownRefusal
    ? 'Try again'
    : stage === 'running'
      ? 'Go back to the call'
      : info.discussion
        ? 'Join the discussion'
        : 'Enter the interview room';

  const { discussion } = info;
  // Those who come back, or try again, know it already.
  const needsDialog = hasFullScreen && stage === 'open' && !shownRefusal && !isFullScreenRefused;
  const countdown = !canEnter && stage !== 'over' && leftS > 0 && leftS < DAY_S && (
    <p className="flex min-h-12 items-center gap-2 rounded-full bg-sun px-6 text-lg font-extrabold text-sun-foreground tabular-nums">
      <ClockIcon aria-hidden className="size-5 shrink-0" />
      <span role="timer" aria-live="off">
        Starts in {formatDuration(leftS)}
      </span>
    </p>
  );
  const problem = shownRefusal
    ? shownRefusal.status === 429
      ? 'Too many tries from your network. Please wait a few minutes, then try again.'
      : shownRefusal.message
    : canEnter && isFullScreenRefused
      ? 'Your browser refused full screen. Allow it for this page, then enter again.'
      : null;

  return (
    <div className="flex flex-1 flex-col gap-8 duration-500 fade-in-0 slide-in-from-bottom-2 motion-safe:animate-in">
      {discussion && (
        <p className="-mb-4 font-bold panel:hidden">
          Step {position.number} of {position.total} · {position.name}
        </p>
      )}
      {discussion ? (
        <DiscussionLobby discussion={discussion} minutes={info.minutes} headingRef={headingRef}>
          <p role="status">
            <strong>{title}.</strong> {text}
          </p>
          {countdown}
        </DiscussionLobby>
      ) : (
        <StepHero
          position={position}
          isLive
          title={title}
          text={text}
          picture={<InterviewersAtTable className="mx-auto max-w-115 self-end" />}
        >
          {countdown}
        </StepHero>
      )}
      <SplitLayout className="panel:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] panel:gap-8">
        <section className="flex min-w-0 flex-col gap-4">
          <h2>Good to know</h2>
          <LobbyList
            items={[
              { icon: ClockIcon, text: `The whole call takes about ${info.minutes} minutes.` },
              {
                icon: RotateCcwIcon,
                text: 'If your connection drops, open this page again. You go on where you stopped.',
              },
            ]}
          />
        </section>
        <Panel as="aside" tone="mint">
          <h2>Before you go in</h2>
          <LobbyList items={TIPS} />
        </Panel>
      </SplitLayout>
      <StepFooter
        label="Final step"
        title={canEnter ? 'You can go in' : 'Almost there'}
        text={
          stage === 'running'
            ? 'You go on where you stopped.'
            : stage === 'over'
              ? 'The time for this call is over.'
              : `The time starts when the first ${info.interviewers.length ? 'interviewer' : 'person'} speaks.`
        }
        onBack={stage === 'over' ? undefined : props.onTestAgain}
        isBackDisabled={isJoining}
        notice={
          problem && (
            <Alert variant="destructive">
              <CircleAlertIcon aria-hidden />
              <AlertDescription>{problem}</AlertDescription>
            </Alert>
          )
        }
      >
        {canEnter && (
          <Button
            type="button"
            size="lg"
            className="max-w-full whitespace-normal"
            // Focus stays on the button when entering fails.
            focusableWhenDisabled
            disabled={isBlocked}
            aria-busy={isJoining}
            onClick={() => {
              if (isBlocked) return;
              if (needsDialog) setIsAsking(true);
              else onEnter();
            }}
          >
            {isJoining ? 'Opening the room…' : enterLabel}
            {isJoining ? (
              <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />
            ) : (
              <ArrowRightIcon aria-hidden />
            )}
          </Button>
        )}
      </StepFooter>
      <StartDialog
        title={`Get ready for your ${getCallWord(info)}`}
        isOpen={isAsking && canEnter}
        onOpenChange={setIsAsking}
        onStart={() => {
          setIsAsking(false);
          onEnter();
        }}
      />
    </div>
  );
}
