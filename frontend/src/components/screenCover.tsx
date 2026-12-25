'use client';

import { MaximizeIcon } from 'lucide-react';
import { useEffect, useId, useRef, useState, type ReactNode } from 'react';

import { LeaveWarning } from '@/components/leaveWarning';
import { Button } from '@/components/ui/button';
import { openFullScreen, type LockReason } from '@/lib/hooks/useScreenLock';

type StepKind = 'test' | 'interview';
type ScreenCoverProps = {
  reason: LockReason | null;
  kind: StepKind;
  /** Set when the person left too often and the step is being handed in. */
  handIn?: { isFailed: boolean; onRetry: () => void } | null;
  /** From `useLeaveLimit`. It lies over the cover too. */
  warning: { isOpen: boolean; onClose: () => void };
  children: ReactNode;
};

/**
 * Hides a running step while the person is not in full screen or not in this window. The step stays mounted below,
 * so nothing written is lost. Dialogs open outside of it: close them while there is a `reason` or a `warning`.
 */
export function ScreenCover({ reason, kind, handIn, warning, children }: ScreenCoverProps) {
  return (
    <>
      <div inert={!!reason || !!handIn} className="contents">
        {children}
      </div>
      {handIn ? <HandInCover kind={kind} {...handIn} /> : reason && <Cover reason={reason} kind={kind} />}
      <LeaveWarning
        kind={kind}
        isOpen={warning.isOpen}
        onClose={() => {
          warning.onClose();
          // One click for both. When the browser refuses, the cover still has its own button.
          if (reason === 'full_screen') void openFullScreen();
        }}
      />
    </>
  );
}

const COVER_CLASSNAME =
  'fixed inset-0 z-50 flex flex-col items-center justify-center gap-4 overflow-y-auto bg-background p-6 text-center outline-none';

function HandInCover({ kind, isFailed, onRetry }: { kind: StepKind; isFailed: boolean; onRetry: () => void }) {
  return (
    <div role="alert" className={COVER_CLASSNAME}>
      <h2>You left the {kind} more than once</h2>
      <p className="max-w-prose text-lg">
        {isFailed
          ? 'We could not submit your answers. Check your connection and try again.'
          : 'We are submitting your answers. Keep this page open for a moment.'}
      </p>
      {isFailed && (
        <Button type="button" size="lg" onClick={onRetry}>
          Submit my answers
        </Button>
      )}
    </div>
  );
}

function Cover({ reason, kind }: { reason: LockReason; kind: StepKind }) {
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
      className={COVER_CLASSNAME}
    >
      <h2 id={`${id}-title`}>
        {reason === 'full_screen' ? `The ${kind} runs in full screen only` : `Come back to the ${kind}`}
      </h2>
      <p id={`${id}-text`} className="max-w-prose text-lg">
        The questions are hidden until you{' '}
        {reason === 'full_screen' ? 'go back to full screen' : 'click in this window'}. The clock keeps running, and
        leaving is noted. If you open another tab or window more than once, the {kind} is submitted.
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
