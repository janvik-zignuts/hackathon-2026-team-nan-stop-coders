'use client';

import { CircleAlertIcon } from 'lucide-react';
import { useEffect, useEffectEvent } from 'react';

import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';

import { formatDuration, formatMoment } from '../format';
import type { InterviewInfo } from '../types';
import { useClock } from '../useClock';

const DAY_S = 24 * 60 * 60;
const TIPS = ['Close other apps and tabs.', 'Put your phone on silent.', 'Sit alone in a quiet room.'];

type WaitingStepProps = {
  info: InterviewInfo;
  /** Difference between the clock of the server and of this computer. */
  clockOffsetMs: number;
  isJoining: boolean;
  error: string | null;
  onEnter: () => void;
  onTimeReached: () => void;
};

export function WaitingStep({ info, clockOffsetMs, isJoining, error, onEnter, onTimeReached }: WaitingStepProps) {
  const now = useClock(clockOffsetMs);
  const leftS = Math.ceil((Date.parse(info.starts_at) - now) / 1000);
  const isWaitingRoomOpen = now >= Date.parse(info.waiting_room_at);
  const isOpen = info.state === 'open' || info.state === 'running';
  // The server decides when it opens. The countdown only says when to ask.
  const shouldAsk = !isOpen && leftS <= 0;
  const askServer = useEffectEvent(onTimeReached);

  useEffect(() => {
    if (!shouldAsk) return;
    askServer();
    const timer = setInterval(askServer, 5000);
    return () => clearInterval(timer);
  }, [shouldAsk]);

  const startsAt = formatMoment(info.starts_at, info.time_zone);
  return (
    <SplitLayout>
      <div className="flex min-w-0 flex-col gap-6">
        {isOpen ? (
          <div className="space-y-2">
            <h1>{info.state === 'running' ? 'Your interview is waiting for you' : 'You can start now'}</h1>
            <p className="text-muted-foreground">
              {info.state === 'running'
                ? 'You go on where you stopped.'
                : `Start any time until ${formatMoment(info.ends_at, info.time_zone)}. The time starts when the first interviewer speaks.`}
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            <h1>{isWaitingRoomOpen ? 'You are in the waiting room' : 'You are early'}</h1>
            <p className="text-muted-foreground">
              Your interview starts on {startsAt}.{' '}
              {isWaitingRoomOpen
                ? 'Keep this page open. The button appears by itself.'
                : 'You can close this page and come back with the same link.'}
            </p>
            {leftS > 0 && leftS < DAY_S && (
              <p className="text-display-sm font-extrabold tabular-nums" role="timer">
                {formatDuration(leftS)}
              </p>
            )}
          </div>
        )}
        {error && (
          <Alert variant="destructive">
            <CircleAlertIcon aria-hidden />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        {isOpen && (
          <Button
            type="button"
            size="lg"
            className="self-start"
            disabled={isJoining}
            aria-busy={isJoining}
            onClick={onEnter}
          >
            {isJoining ? 'Opening the room…' : 'Enter the interview room'}
          </Button>
        )}
      </div>
      <Panel as="aside" tone="sun">
        <h2>Before you go in</h2>
        <ul className="list-disc space-y-2 pl-5">
          {TIPS.map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
      </Panel>
    </SplitLayout>
  );
}
