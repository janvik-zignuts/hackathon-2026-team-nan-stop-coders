'use client';

import { PlusIcon } from 'lucide-react';
import { useRef } from 'react';

import { cn } from '@/lib/utils';

import { gsap, MOTION_OK, useGSAP } from '../motion';

type FaqItemProps = {
  question: string;
  answer: string;
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
  /** The state in the first HTML. After that, the animation sets the `open` attribute, so do not change it. */
  defaultOpen: boolean;
};

/** A native disclosure that eases open and closed. The parent decides which one is open. */
export function FaqItem({ question, answer, isOpen, onOpenChange, defaultOpen }: FaqItemProps) {
  const details = useRef<HTMLDetailsElement>(null);
  const panel = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      const item = details.current;
      if (!item) return;
      // Already there: the first render, or the browser opened it itself.
      if (item.open === isOpen && !gsap.isTweening(panel.current)) return;

      // Changed while it moves, it turns around from where it is. Only a closed item starts at zero.
      if (isOpen && !item.open) {
        item.open = true;
        gsap.set(panel.current, { height: 0, opacity: 0 });
      }
      gsap.to(panel.current, {
        height: isOpen ? 'auto' : 0,
        opacity: isOpen ? 1 : 0,
        duration: window.matchMedia(MOTION_OK).matches ? 0.45 : 0,
        ease: 'power2.inOut',
        overwrite: true,
        onComplete: () => {
          // The browser hides the answer at once when `open` goes, so it goes last.
          if (!isOpen) item.open = false;
          gsap.set(panel.current, { clearProps: 'height,opacity' });
        },
      });
    },
    { dependencies: [isOpen] },
  );

  return (
    <details
      ref={details}
      open={defaultOpen}
      data-reveal
      className="rounded-xl border-2 border-transparent bg-muted px-5 transition-colors duration-300 open:border-primary open:bg-background"
      // The browser can also open it, for example for a match in "Find in page".
      onToggle={(event) => onOpenChange(event.currentTarget.open)}
    >
      <summary
        onClick={(event) => {
          event.preventDefault();
          onOpenChange(!isOpen);
        }}
        className="flex min-h-16 cursor-pointer list-none items-center justify-between gap-4 text-lg font-bold [&::-webkit-details-marker]:hidden"
      >
        {question}
        <span
          className={cn(
            'flex size-9 shrink-0 items-center justify-center rounded-full transition-[rotate,background-color,color] duration-450 ease-in-out motion-reduce:transition-none',
            isOpen ? 'rotate-45 bg-primary text-primary-foreground' : 'bg-background',
          )}
        >
          <PlusIcon aria-hidden className="size-5" />
        </span>
      </summary>
      <div ref={panel} className="overflow-hidden">
        <p className="max-w-[68ch] pb-5 md:pe-10">{answer}</p>
      </div>
    </details>
  );
}
