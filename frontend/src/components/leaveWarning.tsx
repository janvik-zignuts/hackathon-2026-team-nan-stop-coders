'use client';

import { TriangleAlertIcon } from 'lucide-react';

import { KeepWhileClosing } from '@/components/keepWhileClosing';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';

type LeaveWarningProps = { isOpen: boolean; kind: 'test' | 'interview'; onClose: () => void };

/** The one warning for opening another tab or window. In the middle and red, so nobody can miss it. */
export function LeaveWarning({ isOpen, kind, onClose }: LeaveWarningProps) {
  return (
    <AlertDialog open={isOpen} onOpenChange={(next) => !next && onClose()}>
      <KeepWhileClosing isOpen={isOpen}>
        <AlertDialogContent className="justify-items-center gap-4 bg-destructive p-8 text-center text-destructive-foreground data-[size=default]:max-w-[calc(100%-2rem)] data-[size=default]:sm:max-w-lg">
          <TriangleAlertIcon aria-hidden className="size-16" />
          <AlertDialogTitle className="text-2xl leading-snug font-extrabold">
            Warning: you left the {kind}
          </AlertDialogTitle>
          <AlertDialogDescription className="text-lg text-destructive-foreground">
            This is your only warning. If you open another tab or window again, the {kind} is submitted and you cannot
            come back.
          </AlertDialogDescription>
          <AlertDialogAction
            type="button"
            size="lg"
            className="mt-2 bg-background text-destructive hover:bg-background/90 focus-visible:outline-current"
            onClick={onClose}
          >
            I understand
          </AlertDialogAction>
        </AlertDialogContent>
      </KeepWhileClosing>
    </AlertDialog>
  );
}
