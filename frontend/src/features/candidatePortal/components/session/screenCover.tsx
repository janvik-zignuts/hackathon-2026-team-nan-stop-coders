'use client';

import { MaximizeIcon } from 'lucide-react';
import { useEffect, useId, useRef, useState, type ReactNode } from 'react';

import { Button } from '@/components/ui/button';

import { openFullScreen, type LockReason } from '../../useScreenChecks';

type ScreenCoverProps = { reason: LockReason | null; kind: 'test' | 'interview'; children: ReactNode };

/**
 * Hides a running step while the person is not in full screen or not in this window. The step stays mounted below,
 * so nothing written is lost. Dialogs open outside of it: close them while there is a `reason`.
 */
export function ScreenCover({ reason, kind, children }: ScreenCoverProps) {
  return (
    <>
      <div inert={!!reason} className="contents">
        {children}
      </div>
      {reason && <Cover reason={reason} kind={kind} />}
    </>
  );
}

function Cover({ reason, kind }: { reason: LockReason; kind: 'test' | 'interview' }) {
  const id = useId();
  const cover = useRef<HTMLDivElement>(null);
  const [isRefused, setIsRefused] = useState(false);

  // The field that had the focus is covered now.
  useEffect(() => cover.current?.focus(), []);

  return (
    <div
      ref={cover}
      role="alertdialog"
      aria-modal
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-text`}
      tabIndex={-1}
      className="fixed inset-0 z-50 flex flex-col items-center justify-center gap-4 overflow-y-auto bg-background p-6 text-center outline-none"
    >
      <h2 id={`${id}-title`}>
        {reason === 'full_screen' ? `The ${kind} runs in full screen only` : `Come back to the ${kind}`}
      </h2>
      <p id={`${id}-text`} className="max-w-prose text-lg">
        The questions are hidden until you{' '}
        {reason === 'full_screen' ? 'go back to full screen' : 'click in this window'}. The clock keeps running, and
        leaving is noted. Your answers so far are safe.
      </p>
      {reason === 'full_screen' && (
        <Button type="button" size="lg" onClick={async () => setIsRefused(!(await openFullScreen()))}>
          <MaximizeIcon aria-hidden />
          Go back to full screen
        </Button>
      )}
      {isRefused && (
        <p role="alert" className="rounded-lg bg-danger p-3 text-danger-foreground">
          Your browser refused full screen. Allow it for this page and try again.
        </p>
      )}
    </div>
  );
}
