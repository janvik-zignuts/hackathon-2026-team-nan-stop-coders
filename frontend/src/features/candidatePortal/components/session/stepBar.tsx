'use client';

import { ClockIcon } from 'lucide-react';
import { useState } from 'react';

import { LeaveNotice } from '@/components/leaveNotice';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { StepKind } from '@/lib/roundKind';
import { cn } from '@/lib/utils';

import type { SaveState } from '../../answerQueue';
import { clockText } from '../../useServerClock';

const LOW_TIME_SECONDS = 5 * 60;

type StepBarProps = {
  kind: StepKind;
  seconds: number;
  saveState: SaveState;
  /** Shown when everything is saved. */
  savedText: string;
  leaves: number;
};

/** Stays at the top of a running step: is it saved, and how much time is left. */
export function StepBar({ kind, seconds, saveState, savedText, leaves }: StepBarProps) {
  const [isTimeHidden, setIsTimeHidden] = useState(false);
  const isLow = seconds <= LOW_TIME_SECONDS;
  const saveText = {
    saved: savedText,
    saving: 'Saving…',
    failed: 'Not saved yet. We keep trying, so stay on this page.',
  };

  return (
    <>
      <div className="sticky top-0 z-10 -mx-4 flex flex-wrap items-center justify-between gap-3 border-b bg-background px-4 py-3">
        <p role="status" className={cn(saveState === 'failed' && 'font-bold text-destructive')}>
          {saveText[saveState]}
        </p>
        <div className="flex items-center gap-2">
          {!isTimeHidden && (
            <Badge
              variant={isLow ? 'destructive' : 'sun'}
              role="timer"
              className="px-3.5 py-1.5 text-base tabular-nums [&>svg]:size-5!"
            >
              <ClockIcon aria-hidden />
              {clockText(seconds)} left
            </Badge>
          )}
          <Button type="button" variant="ghost" onClick={() => setIsTimeHidden((isHidden) => !isHidden)}>
            {isTimeHidden ? 'Show time' : 'Hide time'}
          </Button>
        </div>
        <LeaveNotice count={leaves} kind={kind} />
      </div>
      {/* Read aloud once, not every second. */}
      <p className="sr-only" aria-live="assertive">
        {isLow && seconds > 0 && 'Less than 5 minutes left.'}
      </p>
    </>
  );
}

type TimeUpProps = { isSubmitting: boolean; onNext: () => void };

/** Between the end of the time and the next screen. */
export function TimeUp({ isSubmitting, onNext }: TimeUpProps) {
  return (
    <Panel tone="sun" role="status">
      <p>The time is over. {isSubmitting ? 'We are submitting your work.' : 'What was saved counts.'}</p>
      {!isSubmitting && (
        <Button type="button" variant="outline" className="self-start" onClick={onNext}>
          See what is next
        </Button>
      )}
    </Panel>
  );
}
