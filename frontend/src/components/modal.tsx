'use client';

import { XIcon } from 'lucide-react';
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ComponentProps,
  type FocusEvent,
  type MouseEvent,
  type ReactNode,
} from 'react';

import { KeepWhileClosing } from '@/components/keepWhileClosing';
import { Button } from '@/components/ui/button';
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog';
import { cn } from '@/lib/utils';

const SIZES = { sm: 'sm:max-w-sm', md: 'sm:max-w-md', lg: 'sm:max-w-2xl', xl: 'sm:max-w-4xl' };

// The close buttons. Leaving a field for one of them is giving up on it, not finishing it.
const DISMISS = {
  'data-dismiss': true,
  // Keeps the focus in the field, so that pressing the button does not blur it.
  onMouseDown: (event: MouseEvent) => event.preventDefault(),
};

const BusyContext = createContext<{ isBusy: boolean; setIsBusy: (isBusy: boolean) => void }>({
  isBusy: false,
  setIsBusy: () => {},
});

type ModalProps = Pick<ComponentProps<typeof Dialog>, 'open' | 'onOpenChange'> & {
  title: string;
  description?: string;
  /** Decoration beside the title, or above it when centred. */
  icon?: ReactNode;
  /** For a short message, such as that something worked: everything in the header sits in the middle. */
  isCentered?: boolean;
  size?: keyof typeof SIZES;
  showCloseButton?: boolean;
  /** Off by default: a stray click must not throw away what was typed, or a link that is shown only once. */
  closeOnOutsideClick?: boolean;
  /** Closes by itself after this time, shown as a ring emptying around the close button. Hovering pauses it. */
  closeAfterMs?: number;
  /** The content, ending in a `ModalFooter` when it has actions. */
  children: ReactNode;
};

/**
 * The one pop-up of the app. The header stays in place, the content scrolls and the footer stays at the bottom.
 * The caller owns `open`. To ask before an action, use `ConfirmDialog`.
 */
export function Modal({
  open = false,
  onOpenChange,
  title,
  description,
  icon,
  isCentered = false,
  size = 'md',
  showCloseButton = true,
  closeOnOutsideClick = false,
  closeAfterMs,
  children,
}: ModalProps) {
  const [isBusy, setIsBusy] = useState(false);
  const closeButtonRef = useRef<HTMLButtonElement>(null);

  // A ref, because the content stops rendering while the pop-up closes, so it cannot see new state.
  const isClosing = useRef(false);
  useEffect(() => {
    if (open) isClosing.current = false;
  }, [open]);

  // Stops the fields' own blur handlers, and with them validation.
  const skipValidationOnDismiss = (event: FocusEvent) => {
    const next = event.relatedTarget;
    if (isClosing.current || (next instanceof Element && next.closest('[data-dismiss]'))) event.stopPropagation();
  };

  return (
    <Dialog
      open={open}
      disablePointerDismissal={!closeOnOutsideClick}
      // While something is being saved it stays open, so the answer has somewhere to show.
      onOpenChange={(next, details) => {
        if (!next && isBusy) return;
        isClosing.current = !next;
        onOpenChange?.(next, details);
      }}
    >
      <KeepWhileClosing isOpen={open}>
        <DialogContent
          showCloseButton={false}
          onBlurCapture={skipValidationOnDismiss}
          className={cn('group/modal flex max-h-[calc(100dvh-2rem)] flex-col gap-0 overflow-hidden p-0', SIZES[size])}
        >
          <BusyContext value={{ isBusy, setIsBusy }}>
            <div
              className={cn(
                'flex gap-3 px-6 pt-6 pb-3',
                isCentered ? 'flex-col items-center pt-10 text-center' : ['items-start', showCloseButton && 'pr-18'],
              )}
            >
              {icon && (
                <span
                  aria-hidden
                  className={cn(
                    'flex size-11 shrink-0 items-center justify-center rounded-full bg-muted text-primary [&_svg]:size-5',
                    isCentered &&
                      'size-20 animate-in duration-300 zoom-in-50 fade-in motion-reduce:animate-none [&_svg]:size-10',
                  )}
                >
                  {icon}
                </span>
              )}
              <div className="flex min-w-0 flex-col gap-2">
                <DialogTitle className="text-xl leading-snug font-extrabold">{title}</DialogTitle>
                {description && <DialogDescription>{description}</DialogDescription>}
              </div>
            </div>
            {/* A footer reaches the bottom edge itself. Without one, the content needs the space. */}
            <div className="min-h-0 overflow-y-auto px-6 pt-2 [&:not(:has([data-slot=modal-footer]))]:pb-6">
              {children}
            </div>
            {/* Last in the page, so that opening focuses the first field and not this button. */}
            {showCloseButton && (
              <DialogClose
                {...DISMISS}
                ref={closeButtonRef}
                disabled={isBusy}
                render={<Button variant="outline" size="icon" className="absolute top-4 right-4" />}
              >
                <XIcon aria-hidden />
                <span className="sr-only">Close</span>
              </DialogClose>
            )}
            {closeAfterMs && (
              <svg
                aria-hidden
                viewBox="0 0 44 44"
                className="pointer-events-none absolute top-4 right-4 size-11 -rotate-90 text-primary"
              >
                <circle
                  cx="22"
                  cy="22"
                  r="20.5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="3"
                  strokeLinecap="round"
                  pathLength="100"
                  strokeDasharray="100"
                  className="animate-countdown group-hover/modal:[animation-play-state:paused]"
                  style={{ animationDuration: `${closeAfterMs}ms` }}
                  onAnimationEnd={() => closeButtonRef.current?.click()}
                />
              </svg>
            )}
          </BusyContext>
        </DialogContent>
      </KeepWhileClosing>
    </Dialog>
  );
}

/**
 * The actions of a `Modal`: side by side at the end, stacked on a phone with the main one on top.
 * Put `ModalCancel` first. In a form, render it inside the `<form>`, as its last child.
 */
export function ModalFooter({ isBusy = false, children }: { isBusy?: boolean; children: ReactNode }) {
  const { setIsBusy } = useContext(BusyContext);

  useEffect(() => {
    setIsBusy(isBusy);
    return () => setIsBusy(false);
  }, [isBusy, setIsBusy]);

  return (
    <div
      data-slot="modal-footer"
      className="sticky bottom-0 z-10 -mx-6 flex flex-col-reverse gap-2 border-t bg-popover px-6 py-4 sm:flex-row sm:justify-end"
    >
      {children}
    </div>
  );
}

/** Closes the `Modal` it is in. */
export function ModalCancel({ children = 'Cancel' }: { children?: ReactNode }) {
  const { isBusy } = useContext(BusyContext);
  return (
    <DialogClose {...DISMISS} disabled={isBusy} render={<Button type="button" variant="outline" />}>
      {children}
    </DialogClose>
  );
}
