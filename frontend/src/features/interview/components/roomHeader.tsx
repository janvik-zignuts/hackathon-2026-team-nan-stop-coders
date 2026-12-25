'use client';

import { Logo } from '@/components/logo';

import { formatDuration } from '../format';
import type { InterviewInfo, RoomTime } from '../types';
import { useClock } from '../useClock';

type RoomHeaderProps = {
  info: Pick<InterviewInfo, 'job_title' | 'company'>;
  isRecording: boolean;
  time: RoomTime | null;
  /** Off while the chat covers the page. */
  inert: boolean;
};

export function RoomHeader({ info, isRecording, time, inert }: RoomHeaderProps) {
  return (
    <header
      inert={inert}
      className="flex shrink-0 items-center justify-between gap-x-6 border-b pt-[max(0.75rem,env(safe-area-inset-top))] pr-[max(1rem,env(safe-area-inset-right))] pb-3 pl-[max(1rem,env(safe-area-inset-left))] lg:px-6 lg:py-4 short:pt-2 short:pb-2"
    >
      <Logo className="max-sm:text-lg" />
      <p className="min-w-0 truncate font-bold max-md:hidden">
        {info.job_title}, {info.company}
      </p>
      <div className="flex items-center gap-3">
        {isRecording && (
          <span className="flex items-center gap-2 max-sm:text-sm">
            <span aria-hidden className="size-2.5 rounded-full bg-destructive" />
            Recording
          </span>
        )}
        {time && <TimeLeft time={time} />}
      </div>
    </header>
  );
}

function TimeLeft({ time }: { time: RoomTime }) {
  const now = useClock();
  const passed = time.isPaused ? 0 : Math.max(0, now - time.syncedAt) / 1000;
  return (
    <span role="timer" className="rounded-full bg-muted px-3 py-0.5 text-sm font-bold whitespace-nowrap tabular-nums">
      {formatDuration(time.leftS - passed)} left
    </span>
  );
}
