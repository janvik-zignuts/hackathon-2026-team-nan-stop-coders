'use client';

import { useRef, type ReactNode } from 'react';

import { gsap, MOTION_OK, useGSAP } from '../motion';

/** The same conditions under which the cards stick (see `JourneySection`). */
const CARDS_STICK = `(min-width: 64rem) and (min-height: 44rem) and ${MOTION_OK}`;

/** Fills the line beside the steps, and moves each card back a little as the next one covers it. */
export function JourneyMotion({ className, children }: { className?: string; children: ReactNode }) {
  const scope = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      gsap.matchMedia().add(CARDS_STICK, () => {
        const root = scope.current;
        const cards = gsap.utils.toArray<HTMLElement>('[data-card]', root);
        const dots = gsap.utils.toArray<HTMLElement>('[data-dot]', root);
        const list = cards[0]?.parentElement;
        const covers = cards.slice(0, -1);
        if (!list || !covers.length) return;

        const getTop = (card: HTMLElement | undefined) => (card ? parseFloat(getComputedStyle(card).top) : 0);

        gsap.set(dots.slice(1), { opacity: 0 });
        gsap.set('[data-line]', { scaleY: 0 });

        const timeline = gsap.timeline({
          defaults: { ease: 'none' },
          scrollTrigger: {
            // The list, because the cards themselves move while they stick.
            trigger: list,
            start: () => `top ${getTop(cards[0])}px`,
            // Until the last card has arrived on the pile.
            end: () => {
              const gap = parseFloat(getComputedStyle(list).rowGap) || 0;
              const heights = covers.reduce((total, card) => total + card.offsetHeight + gap, 0);
              return `+=${heights - getTop(cards.at(-1)) + getTop(cards[0])}`;
            },
            scrub: true,
            invalidateOnRefresh: true,
          },
        });

        timeline.to('[data-line]', { scaleY: 1, duration: covers.length }, 0);
        covers.forEach((card, index) => {
          timeline.to(card.firstElementChild, { scale: 0.95, transformOrigin: '50% 0%', duration: 1 }, index);
        });
        dots.slice(1).forEach((dot, index) => {
          timeline.to(dot, { opacity: 1, duration: 0.2 }, index + 0.8);
        });
      });
    },
    { scope },
  );

  return (
    <div ref={scope} className={className}>
      {children}
    </div>
  );
}
