'use client';

import { useEffect, useState } from 'react';

import { FileDropArt } from '@/components/fileDropArt';
import { Panel } from '@/components/panel';
import { Steps } from '@/components/steps';
import { plural } from '@/lib/plural';

import type { BackgroundJobStatus } from '../types';

const SLOW_AFTER_SECONDS = 30;
const STEPS = ['In the queue', 'Comparing', 'Result'];

const COMPARING = {
  step: 1,
  title: 'AI is comparing the resume…',
  text: 'It looks for each skill of the position in the resume.',
};
const ENDED = { step: 2, title: 'Getting the result…', text: 'AI has finished. The match shows here in a moment.' };
const PROGRESS: Record<BackgroundJobStatus, typeof COMPARING> = {
  queued: { step: 0, title: 'The resume is in the queue…', text: 'AI starts as soon as it is free.' },
  running: COMPARING,
  done: ENDED,
  failed: { ...ENDED, text: 'The match has ended. The result shows here in a moment.' },
};

type MatchProgressProps = {
  /** How far the server is. Omit when it is not known, such as after the page was opened again. */
  jobStatus?: BackgroundJobStatus;
};

/** Stands where the match will be, while AI compares the resume with the position. */
export function MatchProgress({ jobStatus }: MatchProgressProps) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const startedAt = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 1000);
    return () => clearInterval(timer);
  }, []);
  const { step, title, text } = jobStatus ? PROGRESS[jobStatus] : COMPARING;

  return (
    <Panel tone="mint" className="border-primary" aria-label="Match with the position">
      <div className="flex flex-wrap items-center gap-5">
        <FileDropArt isReading />
        <div className="flex min-w-0 flex-[1_1_13.75rem] flex-col gap-2">
          <div role="status" className="flex flex-col gap-2">
            <h2>{title}</h2>
            <p>{text}</p>
            {seconds >= SLOW_AFTER_SECONDS && (
              <p>This takes longer than usual. You can leave this page and come back later.</p>
            )}
          </div>
          {/* Outside the status, so that a screen reader does not read every second. */}
          <p className="text-sm text-muted-foreground tabular-nums">
            This page updates by itself.{jobStatus && seconds > 0 && ` ${plural(seconds, 'second')} so far.`}
          </p>
        </div>
      </div>
      {jobStatus && (
        <Steps steps={STEPS} current={step} className="grid-cols-[repeat(auto-fit,minmax(min(11rem,100%),1fr))]" />
      )}
    </Panel>
  );
}
