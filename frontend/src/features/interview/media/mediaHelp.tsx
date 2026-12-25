'use client';

import { useEffect, useEffectEvent, useRef } from 'react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import type { MediaIssue } from '../types';

type MediaHelpProps = {
  issue: MediaIssue;
  /** Moves the focus to the heading when the help appears. Only for the first one on the page. */
  takesFocus: boolean;
  onCheck: () => void;
};

/** One problem with the microphone or the camera, and how to solve it. */
export function MediaHelp({ issue, takesFocus, onCheck }: MediaHelpProps) {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const moveFocus = useEffectEvent(() => {
    if (takesFocus) headingRef.current?.focus();
  });
  useEffect(() => moveFocus(), []);

  return (
    <Panel tone="sun" className="duration-300 zoom-in-95 slide-in-from-bottom-2 motion-safe:animate-in">
      <h2 ref={headingRef} tabIndex={-1}>
        {issue.title}
      </h2>
      <p>{issue.text}</p>
      <ol className="flex flex-col gap-3">
        {issue.steps.map((step, index) => (
          <li key={step} className="flex items-start gap-3">
            <span
              aria-hidden
              className="grid size-8 shrink-0 place-items-center rounded-full bg-background font-extrabold tabular-nums"
            >
              {index + 1}
            </span>
            <span className="min-w-0 pt-1">{step}</span>
          </li>
        ))}
      </ol>
      <Button type="button" className="self-start" onClick={onCheck}>
        Check again
      </Button>
      <p>Still stuck? Reply to your invitation email.</p>
    </Panel>
  );
}
