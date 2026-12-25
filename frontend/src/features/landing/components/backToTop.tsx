'use client';

import { useLenis } from 'lenis/react';
import { useId, useRef, useState } from 'react';

import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

/** How far down, in pixels, before the button appears. */
const SHOW_AFTER = 400;

/** A solid arrow in a 24x24 box. Its tip is at y=3 and its base at y=21. */
const ARROW = 'M12 3l8 8.5h-4.5V21h-7v-9.5H4z';
const ARROW_BASE = 21;
const ARROW_HEIGHT = 18;

/** A floating button back to the top, whose arrow fills as the page is read. */
export function BackToTop() {
  const [isShown, setIsShown] = useState(false);
  const level = useRef<SVGRectElement>(null);
  const clipId = useId();

  useLenis((lenis) => {
    setIsShown(lenis.scroll > SHOW_AFTER);
    // Set directly: a render on every scroll frame is not needed.
    level.current?.setAttribute('y', String(ARROW_BASE - lenis.progress * ARROW_HEIGHT));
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
        <svg
          aria-hidden
          viewBox="0 0 24 24"
          className="size-7 transition-transform group-hover/top:-translate-y-0.5 motion-reduce:transition-none"
        >
          <clipPath id={clipId}>
            <rect ref={level} x={0} y={ARROW_BASE} width={24} height={ARROW_HEIGHT} />
          </clipPath>
          <path d={ARROW} clipPath={`url(#${clipId})`} className="fill-logo-accent" />
          <path d={ARROW} fill="none" stroke="currentColor" strokeWidth={1.75} strokeLinejoin="round" />
        </svg>
      </TooltipTrigger>
      <TooltipContent>Back to top</TooltipContent>
    </Tooltip>
  );
}
