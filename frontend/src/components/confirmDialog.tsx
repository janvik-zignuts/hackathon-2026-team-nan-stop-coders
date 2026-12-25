'use client';

import { LoaderCircleIcon, XIcon } from 'lucide-react';
import type { ComponentProps } from 'react';

import { KeepWhileClosing } from '@/components/keepWhileClosing';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';

type ConfirmDialogProps = Pick<ComponentProps<typeof AlertDialog>, 'open' | 'onOpenChange'> & {
  title: string;
  description?: string;
  confirmLabel?: string;
  cancelLabel?: string;
  isConfirming?: boolean;
  /** `default` for an action that does not remove anything. */
  confirmVariant?: 'destructive' | 'default';
  onConfirm: () => void;
};

/** Alert dialog that asks before an action that cannot be undone. The caller owns `open`. */
export function ConfirmDialog({
  open = false,
  onOpenChange,
  title,
  description,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  isConfirming = false,
  confirmVariant = 'destructive',
  onConfirm,
}: ConfirmDialogProps) {
  return (
    <AlertDialog open={open} onOpenChange={(next, details) => (next || !isConfirming) && onOpenChange?.(next, details)}>
      <KeepWhileClosing isOpen={open}>
        <AlertDialogContent className="gap-5 p-6 data-[size=default]:sm:max-w-md">
          <AlertDialogHeader className="place-items-start pr-12 text-left">
            <AlertDialogTitle className="text-xl leading-snug font-extrabold">{title}</AlertDialogTitle>
            {description && <AlertDialogDescription>{description}</AlertDialogDescription>}
          </AlertDialogHeader>
          <AlertDialogFooter className="-mx-6 -mb-6 bg-popover px-6 py-4">
            <AlertDialogCancel disabled={isConfirming}>{cancelLabel}</AlertDialogCancel>
            <AlertDialogAction
              variant={confirmVariant}
              disabled={isConfirming}
              aria-busy={isConfirming}
              onClick={onConfirm}
            >
              {isConfirming && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
              {confirmLabel}
            </AlertDialogAction>
          </AlertDialogFooter>
          {/* Last in the page, so that opening focuses the safe button. */}
          <AlertDialogCancel size="icon" disabled={isConfirming} className="absolute top-4 right-4">
            <XIcon aria-hidden />
            <span className="sr-only">Close</span>
          </AlertDialogCancel>
        </AlertDialogContent>
      </KeepWhileClosing>
    </AlertDialog>
  );
}
