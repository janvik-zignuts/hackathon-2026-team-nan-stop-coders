'use client';

import { useLenis } from 'lenis/react';
import { ArrowUpIcon } from 'lucide-react';
import { useRef, useState } from 'react';

import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

/** How far down, in pixels, before the button appears. */
const SHOW_AFTER = 400;

/** A floating button back to the top, with a ring that shows how much of the page has been read. */
export function BackToTop() {
  const [isShown, setIsShown] = useState(false);
  const ring = useRef<SVGCircleElement>(null);

  useLenis((lenis) => {
    setIsShown(lenis.scroll > SHOW_AFTER);
    // Set directly: a render on every scroll frame is not needed.
    ring.current?.setAttribute('stroke-dashoffset', String(100 - lenis.progress * 100));
  });

  return (
    <Tooltip>
      <TooltipTrigger
        render={
          // "#top" is the top of the page in every browser and in Lenis. It needs no element with that id.
          <a
            href="#top"
            aria-label="Back to top"
            className={cn(
              'group/top fixed end-5 bottom-5 z-40 flex size-14 items-center justify-center rounded-full bg-background text-primary shadow-lg transition-[opacity,translate,visibility,background-color,color] duration-300 hover:bg-primary hover:text-primary-foreground motion-reduce:transition-none md:end-8 md:bottom-8',
              isShown ? 'visible translate-y-0 opacity-100' : 'invisible translate-y-4 opacity-0',
            )}
          />
        }
      >
        <svg aria-hidden viewBox="0 0 56 56" className="absolute inset-0 size-full -rotate-90">
          <circle cx={28} cy={28} r={26} fill="none" strokeWidth={3} className="stroke-border" />
          <circle
            ref={ring}
            cx={28}
            cy={28}
            r={26}
            fill="none"
            strokeWidth={3}
            strokeLinecap="round"
            pathLength={100}
            strokeDasharray={100}
            strokeDashoffset={100}
            className="stroke-logo-accent"
          />
        </svg>
        <ArrowUpIcon
          aria-hidden
          className="relative size-6 transition-transform group-hover/top:-translate-y-0.5 motion-reduce:transition-none"
        />
      </TooltipTrigger>
      <TooltipContent>Back to top</TooltipContent>
    </Tooltip>
  );
}
