'use client';

import { CheckIcon } from 'lucide-react';
import { useEffect, useState } from 'react';

import { ProgressBar } from '@/components/progressBar';

export type ReadingStage = 'uploading' | 'reading' | 'done';

const LABELS: Record<ReadingStage, string> = { uploading: 'Uploading', reading: 'Reading', done: 'Completed' };
const TICK_MS = 500;

/** Comes closer and closer to the whole way, and never arrives. */
const approach = (seconds: number, pace: number) => 1 - Math.exp(-seconds / pace);

/**
 * The API says when the reading is over, and not how far it is. So the way there is an estimate by time that stops
 * short of the end, and only the answer of the API makes it 100.
 */
function getPercent(stage: ReadingStage, seconds: number): number {
  if (stage === 'done') return 100;
  return Math.round(stage === 'uploading' ? 20 * approach(seconds, 3) : 20 + 75 * approach(seconds, 20));
}

/** How far the upload and the reading of one resume are. */
export function ReadingProgress({ stage }: { stage: ReadingStage }) {
  const [time, setTime] = useState({ stage, seconds: 0 });
  // Each stage counts from its own start.
  if (time.stage !== stage) setTime({ stage, seconds: 0 });

  const isDone = stage === 'done';
  useEffect(() => {
    if (isDone) return;
    const timer = setInterval(
      () => setTime((current) => ({ ...current, seconds: current.seconds + TICK_MS / 1000 })),
      TICK_MS,
    );
    return () => clearInterval(timer);
  }, [isDone]);

  const percent = getPercent(stage, time.stage === stage ? time.seconds : 0);
  return (
    <div className="flex max-w-md flex-col gap-1.5">
      <div className="flex items-center justify-between gap-3 text-sm font-bold">
        <span className="flex items-center gap-1.5">
          {isDone && <CheckIcon aria-hidden className="size-4 text-primary" />}
          {LABELS[stage]}
        </span>
        <span className="tabular-nums">
          {!isDone && 'About '}
          {percent}%
        </span>
      </div>
      <ProgressBar value={percent} label="Reading the resume" className={isDone ? undefined : 'bg-background'} />
    </div>
  );
}
