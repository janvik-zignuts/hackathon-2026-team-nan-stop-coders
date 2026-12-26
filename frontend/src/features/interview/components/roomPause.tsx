'use client';

import type { Ref } from 'react';

import { Button } from '@/components/ui/button';

import { formatDuration } from '../format';
import type { RoomTime, RoomViewProps } from '../types';
import { useClock } from '../useClock';

type RoomPauseProps = {
  pause: RoomViewProps['pause'];
  time: RoomTime | null;
  isRecording: boolean;
  resumeRef: Ref<HTMLButtonElement>;
};

export function RoomPause({ pause, time, isRecording, resumeRef }: RoomPauseProps) {
  return (
    <div className="flex flex-col items-start gap-2 @3xl:items-center">
      <p className="text-[1.375rem] leading-[1.3] font-extrabold text-balance @3xl:text-[1.75rem]">
        Your interview is paused
      </p>
      <p>
        {pause.reason === 'left_page' && 'We paused it because you left this page. '}
        The time stands still and your microphone is off. Come back when you are ready.
      </p>
      <p>
        {time && <PauseTime time={time} />} The interview ends when your pause time is used up.
        {isRecording && ' The recording goes on during a pause.'}
      </p>
      <Button
        ref={resumeRef}
        type="button"
        size="lg"
        disabled={pause.isBusy}
        focusableWhenDisabled
        aria-busy={pause.isBusy}
        className="mt-1"
        onClick={pause.onResume}
      >
        Go on with the interview
      </Button>
    </div>
  );
}

/** How long the call can still stand still. */
export function PauseTime({ time }: { time: RoomTime }) {
  const now = useClock();
  const leftS = time.pauseLeftS - Math.max(0, now - time.syncedAt) / 1000;
  return (
    <strong role="timer" className="tabular-nums">
      Pause time left: {formatDuration(leftS)}.
    </strong>
  );
}
