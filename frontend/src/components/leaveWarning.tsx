'use client';

import { TriangleAlertIcon } from 'lucide-react';
import { useEffect, useState, type RefObject } from 'react';

import { KeepWhileClosing } from '@/components/keepWhileClosing';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { RETURN_NOTICE_MS } from '@/lib/hooks/useScreenLock';
import { stepWords, type StepKind } from '@/lib/roundKind';

type LeaveWarningProps = {
  isOpen: boolean;
  kind: StepKind;
  /** Where they were typing. */
  returnFocusTo: RefObject<HTMLElement | null>;
  onClose: () => void;
};

/**
 * The one warning for opening another tab or window. In the middle and red, so nobody can miss it. Only its button
 * closes it, and not at once, so that a stray click or key does not close it unread.
 */
export function LeaveWarning({ isOpen, kind, returnFocusTo, onClose }: LeaveWarningProps) {
  return (
    <AlertDialog open={isOpen}>
      <KeepWhileClosing isOpen={isOpen}>
        <AlertDialogContent
          finalFocus={returnFocusTo}
          className="max-h-[calc(100dvh-2rem)] justify-items-center gap-4 overflow-y-auto bg-destructive p-8 text-center text-destructive-foreground data-[size=default]:max-w-[calc(100%-2rem)] data-[size=default]:sm:max-w-lg"
        >
          <TriangleAlertIcon aria-hidden className="size-16" />
          <AlertDialogTitle className="text-2xl leading-snug font-extrabold">
            Warning: you left the {stepWords[kind]}
          </AlertDialogTitle>
          <AlertDialogDescription className="text-lg text-destructive-foreground">
            This is your only warning. If you open another tab or window again, the {stepWords[kind]} is submitted and
            you cannot come back.
          </AlertDialogDescription>
          <UnderstandButton onClick={onClose} />
        </AlertDialogContent>
      </KeepWhileClosing>
    </AlertDialog>
  );
}

/** Mounted anew each time the warning opens, so it always counts from the start. */
function UnderstandButton({ onClick }: { onClick: () => void }) {
  const [leftS, setLeftS] = useState(RETURN_NOTICE_MS / 1000);
  const isWaiting = leftS > 0;
  useEffect(() => {
    if (!isWaiting) return;
    const timer = setInterval(() => setLeftS((left) => left - 1), 1000);
    return () => clearInterval(timer);
  }, [isWaiting]);
  return (
    <AlertDialogAction
      type="button"
      size="lg"
      // Keeps the focus of the pop-up while it cannot be pressed yet.
      focusableWhenDisabled
      disabled={isWaiting}
      className="mt-2 bg-background text-destructive tabular-nums hover:bg-background/90 focus-visible:outline-destructive-foreground"
      onClick={onClick}
    >
      I understand
      {/* Hidden, or a screen reader would say the name again every second. */}
      {isWaiting && <span aria-hidden>({leftS})</span>}
    </AlertDialogAction>
  );
}
