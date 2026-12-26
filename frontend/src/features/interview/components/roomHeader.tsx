'use client';

import { Logo } from '@/components/logo';

import type { InterviewInfo, RoomTime } from '../types';
import { RoomTimer } from './roomTimer';

type RoomHeaderProps = {
  info: Pick<InterviewInfo, 'job_title' | 'company'>;
  isRecording: boolean;
  time: RoomTime | null;
  /** The whole time that `time` counts down from. */
  limitMinutes?: number;
  /** Off while the chat covers the page. */
  inert: boolean;
};

export function RoomHeader({ info, isRecording, time, limitMinutes, inert }: RoomHeaderProps) {
  return (
    <header
      inert={inert}
      className="flex shrink-0 items-center justify-between gap-x-6 border-b pt-[max(0.75rem,env(safe-area-inset-top))] pr-[max(1rem,env(safe-area-inset-right))] pb-3 pl-[max(1rem,env(safe-area-inset-left))] lg:px-6 lg:py-2.5 short:pt-2 short:pb-2"
    >
      <Logo className="max-sm:text-lg" />
      <p className="min-w-0 truncate font-bold max-md:hidden">
        {info.job_title}, {info.company}
      </p>
      <div className="flex items-center gap-3">
        {isRecording && (
          <span className="flex items-center gap-2 text-sm font-bold sm:min-h-9 sm:rounded-full sm:bg-danger sm:px-3.5 sm:text-danger-foreground short:min-h-7">
            <span aria-hidden className="size-2.5 rounded-full bg-destructive" />
            Recording
          </span>
        )}
        {time && <RoomTimer time={time} limitMinutes={limitMinutes} />}
      </div>
    </header>
  );
}
