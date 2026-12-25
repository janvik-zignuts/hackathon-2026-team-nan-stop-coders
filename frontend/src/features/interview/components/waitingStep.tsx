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

import { formatDuration, formatMoment } from '../format';
import { isReloadRefusal } from '../refusals';
import type { InterviewInfo } from '../types';
import { useClock } from '../useClock';
import { useFocusOnMount } from '../useFocusOnMount';
import { InterviewersAtTable } from './interviewArt';
import { LobbyBand } from './lobbyBand';
import { LobbyList } from './lobbyList';

const DAY_S = 24 * 60 * 60;
const ASK_EVERY_MS = 5000;
const TOO_MANY_WAIT_MS = 30_000;
const TIPS = [
  { icon: LayersIcon, text: 'Close other apps and tabs.' },
  { icon: VolumeXIcon, text: 'Put your phone on silent.' },
  { icon: UserIcon, text: 'Sit alone in a quiet room.' },
  { icon: MaximizeIcon, text: 'Stay in full screen. If you leave it, the interview is hidden and we make a note.' },
  {
    icon: AppWindowIcon,
    text: 'Do not open another tab or window. You get one warning. The second time, the interview ends and you cannot come back. A pause and sharing your screen are fine.',
  },
];

type WaitingStepProps = {
  info: InterviewInfo;
  /** Difference between the clock of the server and of this computer. */
  clockOffsetMs: number;
  isJoining: boolean;
  /** Why the last try to enter failed. */
  refusal: ApiError | null;
  /** The browser did not open full screen, so the interview did not start. */
  isFullScreenRefused: boolean;
  onEnter: () => void;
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
  switch (stage) {
    case 'early':
      return {
        title: 'You are early. Nice',
        text: `Your interview starts on ${startsAt}. You can close this page and come back with the same link.`,
      };
    case 'waiting_room':
      return {
        title: 'You are in the waiting room',
        text: `Your interview starts on ${startsAt}. Keep this page open. The button appears by itself.`,
      };
    case 'opening':
      return { title: 'The room opens in a moment', text: 'Take a breath. The button appears by itself.' };
    case 'open':
      return {
        title: 'The room is open',
        text: `Start any time until ${formatMoment(info.ends_at, info.time_zone)}. The time starts when the first interviewer speaks.`,
      };
    case 'running':
      return { title: 'Your interview is waiting for you', text: 'You go on where you stopped.' };
    case 'over':
      return { title: 'The interview time is over', text: 'We are checking your interview.' };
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
  const { info, clockOffsetMs, isJoining, refusal, isFullScreenRefused, onEnter, onTimeReached } = props;
  const now = useClock(clockOffsetMs);
  const isCoolingDown = useCoolDown(refusal);
  const headingRef = useFocusOnMount<HTMLHeadingElement>();
  const stage = getStage(info, now);
  const leftS = Math.ceil((Date.parse(info.starts_at) - now) / 1000);
  const { title, text } = getText(stage, info);
  const canEnter = stage === 'open' || stage === 'running';
  const isBlocked = isJoining || isCoolingDown;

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
      ? 'Go back to the interview'
      : 'Enter the interview room';

  return (
    <div className="flex flex-col gap-8 duration-500 fade-in-0 slide-in-from-bottom-2 motion-safe:animate-in">
      <LobbyBand className="grid grid-cols-[minmax(0,1fr)] items-center gap-5 px-6 pt-7 panel:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] panel:gap-8 panel:px-10 panel:pt-9">
        <div className="flex min-w-0 flex-col items-start gap-4 panel:pb-9">
          {/* Announces a new stage. The countdown stays outside, or it would be read every second. */}
          <div role="status" className="space-y-2">
            <h1 ref={headingRef} tabIndex={-1} className="outline-none">
              {title}
            </h1>
            <p className="text-lg">{text}</p>
          </div>
          {!canEnter && stage !== 'over' && leftS > 0 && leftS < DAY_S && (
            <p className="flex min-h-12 items-center gap-2 rounded-full bg-sun px-6 text-lg font-extrabold text-sun-foreground tabular-nums">
              <ClockIcon aria-hidden className="size-5 shrink-0" />
              <span role="timer" aria-live="off">
                Starts in {formatDuration(leftS)}
              </span>
            </p>
          )}
          {shownRefusal && (
            <Alert variant="destructive">
              <CircleAlertIcon aria-hidden />
              <AlertDescription>
                {shownRefusal.status === 429
                  ? 'Too many tries from your network. Please wait a few minutes, then try again.'
                  : shownRefusal.message}
              </AlertDescription>
            </Alert>
          )}
          {canEnter && isFullScreenRefused && (
            <Alert variant="destructive">
              <CircleAlertIcon aria-hidden />
              <AlertDescription>
                Your browser refused full screen. Allow it for this page, then enter again.
              </AlertDescription>
            </Alert>
          )}
          {canEnter && (
            <Button
              type="button"
              variant="sun"
              size="lg"
              className="max-w-full whitespace-normal"
              // Focus stays on the button when entering fails.
              focusableWhenDisabled
              disabled={isBlocked}
              aria-busy={isJoining}
              onClick={() => {
                if (!isBlocked) onEnter();
              }}
            >
              {isJoining ? (
                <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />
              ) : (
                <ArrowRightIcon aria-hidden />
              )}
              {isJoining ? 'Opening the room…' : enterLabel}
            </Button>
          )}
        </div>
        <InterviewersAtTable className="mx-auto max-w-115 self-end" />
      </LobbyBand>
      <SplitLayout className="panel:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] panel:gap-8">
        <section className="flex min-w-0 flex-col gap-4">
          <h2>Good to know</h2>
          <LobbyList
            items={[
              { icon: ClockIcon, text: `The whole interview takes about ${info.minutes} minutes.` },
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
    </div>
  );
}
