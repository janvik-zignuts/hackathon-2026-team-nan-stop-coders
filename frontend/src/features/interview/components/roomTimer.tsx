'use client';

import { ClockIcon, PauseIcon } from 'lucide-react';

import { plural } from '@/lib/plural';
import { cn } from '@/lib/utils';

import { formatDuration } from '../format';
import type { RoomTime } from '../types';
import { useClock } from '../useClock';

const LOW_S = 5 * 60;
const LAST_S = 60;

type RoomTimerProps = {
  time: RoomTime;
  /** The whole time of this part. Left out when nobody knows it: then the ring stays full. */
  limitMinutes?: number;
};

/** The time that is left, with a ring that empties. It changes colour near the end, and shows when the time stops. */
export function RoomTimer({ time, limitMinutes }: RoomTimerProps) {
  const now = useClock();
  const { isPaused } = time;
  const passed = isPaused ? 0 : Math.max(0, now - time.syncedAt) / 1000;
  const leftS = Math.max(0, time.leftS - passed);
  const limitS = (limitMinutes ?? 0) * 60;
  // The server decides how much time is left. If that is more than the limit, "of 20 min" would be wrong.
  const hasLimit = limitS > 0 && leftS <= limitS + 1;
  const percent = hasLimit ? Math.min(100, (leftS / limitS) * 100) : 100;
  // A quarter for a short call, which would otherwise start with a warning.
  const lowS = limitS > 0 ? Math.min(LOW_S, limitS / 4) : LOW_S;
  const isLast = leftS <= LAST_S;
  const isLow = leftS <= lowS || isLast;
  const Icon = isPaused ? PauseIcon : ClockIcon;

  const getDetail = () => {
    if (isPaused) return 'time stands still';
    return hasLimit ? `left of ${limitMinutes} min` : 'left';
  };
  const getNews = () => {
    if (isPaused || !isLow) return '';
    return `Less than ${plural(isLast ? 1 : Math.ceil(lowS / 60), 'minute')} left.`;
  };

  return (
    <>
      <div
        role="timer"
        className={cn(
          'flex items-center gap-2 rounded-full py-1 pr-3 pl-1 whitespace-nowrap transition-colors duration-450 motion-reduce:transition-none sm:gap-2.5 sm:pr-4.5 short:gap-2 short:pr-3',
          !isLow && 'bg-muted text-foreground',
          isLow && 'bg-warning text-warning-foreground',
          isLast && 'bg-danger text-danger-foreground',
          isPaused && 'bg-sun-soft text-sun-foreground',
        )}
      >
        <span
          aria-hidden
          className={cn(
            'relative grid size-7 shrink-0 place-items-center sm:size-9 short:size-7',
            !isLow && !isPaused && 'text-primary',
          )}
        >
          <svg viewBox="0 0 36 36" className="absolute inset-0 size-full -rotate-90" fill="none" strokeWidth={3.5}>
            <circle cx={18} cy={18} r={16} className="stroke-current opacity-20" />
            {percent > 0 && (
              <circle
                cx={18}
                cy={18}
                r={16}
                pathLength={100}
                strokeDasharray={`${percent} 100`}
                className="stroke-current"
              />
            )}
          </svg>
          <Icon className="size-3.5 sm:size-4 short:size-3.5" />
        </span>
        <span className="flex flex-col gap-0.5">
          <span className="leading-none font-extrabold tabular-nums sm:text-lg sm:leading-none short:text-base short:leading-none">
            {formatDuration(leftS)}
          </span>{' '}
          <span className="sr-only text-sm leading-none sm:not-sr-only short:sr-only">{getDetail()}</span>
        </span>
      </div>
      {/* Twice in a call. The timer itself is never read out by itself. */}
      <span role="status" className="sr-only">
        {getNews()}
      </span>
    </>
  );
}
