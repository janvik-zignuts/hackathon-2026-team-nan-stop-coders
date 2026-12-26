'use client';

import {
  AppWindowIcon,
  CircleAlertIcon,
  ClockIcon,
  EyeOffIcon,
  LoaderCircleIcon,
  MaximizeIcon,
  NotebookPenIcon,
  TriangleAlertIcon,
  type LucideIcon,
} from 'lucide-react';
import { useEffect, useId, useRef, useState, type ReactNode } from 'react';

import { LeaveWarning } from '@/components/leaveWarning';
import { Button } from '@/components/ui/button';
import { openFullScreen, RETURN_NOTICE_MS, type LockReason } from '@/lib/hooks/useScreenLock';
import { stepWords, type StepKind } from '@/lib/roundKind';
import { cn } from '@/lib/utils';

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
  const lastField = useRef<HTMLElement | null>(null);
  // After the cover for "away", so that the click that brings the window back does not close the warning unread.
  const isWarning = warning.isOpen && reason !== 'away';
  const isCovered = !!reason || !!handIn || isWarning;

  // Back to where they were typing, unless something else took the focus, such as the button of a pause.
  useEffect(() => {
    if (isCovered || document.activeElement !== document.body) return;
    lastField.current?.focus({ preventScroll: true });
  }, [isCovered]);

  return (
    <>
      <div
        inert={!!reason || !!handIn}
        className="contents"
        onFocusCapture={({ target }) => {
          lastField.current = target;
        }}
      >
        {children}
      </div>
      {(handIn || reason) && (
        <Backdrop>
          {handIn ? (
            <HandInCard kind={kind} {...handIn} />
          ) : (
            // One pop-up at a time: the red warning comes first.
            reason &&
            !isWarning &&
            (reason === 'returned' ? (
              <ReturnedCard kind={kind} />
            ) : (
              <CoverCard key={reason} reason={reason} kind={kind} />
            ))
          )}
        </Backdrop>
      )}
      <LeaveWarning
        kind={kind}
        isOpen={isWarning}
        returnFocusTo={lastField}
        onClose={() => {
          warning.onClose();
          // One click for both. When the browser refuses, the cover still has its own button.
          if (reason === 'full_screen') void openFullScreen();
        }}
      />
    </>
  );
}

/**
 * Blurs the step so much that nobody can read it, and at once: no fade. A browser that cannot blur gets a solid
 * colour.
 */
function Backdrop({ children }: { children: ReactNode }) {
  return (
    <div className="fixed inset-0 z-50 flex overflow-y-auto bg-secondary p-4 supports-backdrop-filter:bg-foreground/60 supports-backdrop-filter:backdrop-blur-2xl">
      {children}
    </div>
  );
}

const CARD_CLASSNAME =
  'm-auto flex w-full max-w-lg flex-col items-center gap-5 rounded-xl bg-popover p-6 text-center text-popover-foreground ring-1 ring-foreground/10 outline-none duration-250 ease-out fade-in-0 slide-in-from-bottom-6 motion-safe:animate-in sm:p-8';

type CardIconProps = {
  icon: LucideIcon;
  className?: string;
  /** Draws a ring that empties in this time. */
  countdownMs?: number;
};

function CardIcon({ icon: Icon, className, countdownMs }: CardIconProps) {
  return (
    <span
      aria-hidden
      className="relative grid size-18 shrink-0 place-items-center rounded-full bg-warning text-warning-foreground"
    >
      <Icon className={cn('size-9', className)} />
      {countdownMs && (
        <svg viewBox="0 0 72 72" className="absolute inset-0 size-full -rotate-90">
          <circle
            cx="36"
            cy="36"
            r="34"
            fill="none"
            stroke="currentColor"
            strokeWidth="4"
            strokeLinecap="round"
            pathLength="100"
            strokeDasharray="100"
            className="motion-safe:animate-countdown"
            style={{ animationDuration: `${countdownMs}ms` }}
          />
        </svg>
      )}
    </span>
  );
}

function HandInCard({ kind, isFailed, onRetry }: { kind: StepKind; isFailed: boolean; onRetry: () => void }) {
  return (
    <div role="alert" className={CARD_CLASSNAME}>
      <CardIcon
        icon={isFailed ? CircleAlertIcon : LoaderCircleIcon}
        className={cn(!isFailed && 'animate-spin motion-reduce:animate-none')}
      />
      <div className="space-y-2">
        <h2>You left the {stepWords[kind]} more than once</h2>
        <p>
          {isFailed
            ? 'We could not submit your answers. Check your connection and try again.'
            : 'We are submitting your answers. Keep this page open for a moment.'}
        </p>
      </div>
      {isFailed && (
        <Button type="button" size="lg" className="w-full" onClick={onRetry}>
          Submit my answers
        </Button>
      )}
    </div>
  );
}

/** Closes by itself. It shows that the visit was noticed, also when it was too short to count. */
function ReturnedCard({ kind }: { kind: StepKind }) {
  const id = useId();
  const card = useRef<HTMLDivElement>(null);
  useEffect(() => card.current?.focus(), []);
  return (
    <div
      ref={card}
      role="alertdialog"
      aria-modal
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-text`}
      tabIndex={-1}
      className={CARD_CLASSNAME}
    >
      <CardIcon icon={TriangleAlertIcon} countdownMs={RETURN_NOTICE_MS} />
      <h2 id={`${id}-title`}>You left the {stepWords[kind]}</h2>
      {/* Short, because there are only three seconds to read it. */}
      <p id={`${id}-text`}>
        We noticed it. Please stay on this page. If you leave again, the {stepWords[kind]} may be submitted.
      </p>
    </div>
  );
}

const getFacts = (kind: StepKind): { icon: LucideIcon; text: string }[] => [
  { icon: EyeOffIcon, text: `The ${stepWords[kind]} is hidden until you are back.` },
  // An interview can pause, or go on after its time.
  kind === 'test' || kind === 'work_task'
    ? { icon: ClockIcon, text: 'The clock keeps running, and leaving is noted.' }
    : { icon: NotebookPenIcon, text: 'The hiring team sees a note when you leave.' },
  {
    icon: TriangleAlertIcon,
    text: `If you open another tab or window more than once, the ${stepWords[kind]} is submitted.`,
  },
];

function CoverCard({ reason, kind }: { reason: Exclude<LockReason, 'returned'>; kind: StepKind }) {
  const id = useId();
  const card = useRef<HTMLDivElement>(null);
  const [isRefused, setIsRefused] = useState(false);
  const isFullScreen = reason === 'full_screen';

  // The field that had the focus is covered now.
  useEffect(() => card.current?.focus(), []);

  return (
    <div
      ref={card}
      role="alertdialog"
      aria-modal
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-text ${id}-facts`}
      tabIndex={-1}
      className={CARD_CLASSNAME}
    >
      <CardIcon icon={isFullScreen ? MaximizeIcon : AppWindowIcon} />
      <div className="space-y-2">
        <h2 id={`${id}-title`}>{isFullScreen ? 'You left full screen' : `Come back to the ${stepWords[kind]}`}</h2>
        <p id={`${id}-text`}>
          {isFullScreen
            ? `The ${stepWords[kind]} runs in full screen only.`
            : `You are in another window. Click here to go on with the ${stepWords[kind]}.`}
        </p>
      </div>
      <ul id={`${id}-facts`} className="flex w-full flex-col gap-3 rounded-lg bg-muted p-4 text-left">
        {getFacts(kind).map(({ icon: Icon, text }) => (
          <li key={text} className="flex items-start gap-3">
            <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
            <span className="min-w-0">{text}</span>
          </li>
        ))}
      </ul>
      {isRefused && (
        <p role="alert" className="w-full rounded-lg bg-danger p-3 text-danger-foreground">
          Your browser refused full screen. Allow it for this page and try again.
        </p>
      )}
      {isFullScreen ? (
        <Button
          type="button"
          size="lg"
          className="w-full"
          onClick={async () => setIsRefused(!(await openFullScreen()))}
        >
          <MaximizeIcon aria-hidden />
          Go back to full screen
        </Button>
      ) : (
        // Any click in the window brings it back. The button shows where.
        <Button type="button" size="lg" className="w-full" onClick={() => window.focus()}>
          Back to the {stepWords[kind]}
        </Button>
      )}
    </div>
  );
}
