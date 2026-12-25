'use client';

import { useLenis } from 'lenis/react';
import { useRef, type ReactNode } from 'react';

import { gsap, MOTION_OK, playInView, ScrollTrigger, useGSAP } from '../motion';

/**
 * Scroll animation for the landing page. The sections stay server components and say what they want:
 * - `data-reveal`: rises into place when it scrolls into view
 * - `data-motion="bob"` and others (see motion.ts): plays once when it scrolls into view
 * - `data-parallax`: moves slower than the page, at the top of it
 * - `data-drift="24"`: drifts up by this many pixels, twice, while its section passes
 * - `data-magnetic`: leans a little towards a mouse pointer
 * Without JavaScript or with reduced motion, everything is simply visible.
 */
export function LandingMotion({ children }: { children: ReactNode }) {
  const scope = useRef<HTMLDivElement>(null);

  useLenis(() => ScrollTrigger.update(), []);

  useGSAP(
    () => {
      const root = scope.current;
      if (!root) return;

      gsap.matchMedia().add(MOTION_OK, () => {
        // Opacity only, not visibility: the keyboard must still reach links that have not appeared yet.
        // What is already on screen stays: hiding it now would make it blink.
        const revealed = gsap.utils
          .toArray<HTMLElement>('[data-reveal]', root)
          .filter((element) => element.getBoundingClientRect().top > window.innerHeight * 0.9);
        gsap.set(revealed, { opacity: 0, y: 32 });
        ScrollTrigger.batch(revealed, {
          start: 'top 90%',
          once: true,
          onEnter: (batch) =>
            gsap.to(batch, {
              opacity: 1,
              y: 0,
              duration: 0.8,
              ease: 'power3.out',
              stagger: 0.09,
              clearProps: 'opacity,transform',
            }),
        });

        // A component that animates its own parts marks them with data-motion-own.
        playInView(root.querySelectorAll('[data-motion]:not([data-motion-own] *)'), { keepVisible: true });

        gsap.utils.toArray<HTMLElement>('[data-parallax]', root).forEach((element) => {
          gsap.to(element, {
            yPercent: 35,
            scale: 1.15,
            ease: 'none',
            scrollTrigger: { trigger: element.parentElement, start: 'top top', end: 'bottom top', scrub: true },
          });
        });

        gsap.utils.toArray<HTMLElement>('[data-drift]', root).forEach((element) => {
          const distance = Number(element.dataset.drift);
          gsap.fromTo(
            element,
            { y: distance },
            {
              y: -distance,
              ease: 'none',
              scrollTrigger: { trigger: element.parentElement, start: 'top bottom', end: 'bottom top', scrub: true },
            },
          );
        });

        // Opening a question changes the page height, which moves everything below it.
        const observer = new ResizeObserver(() => ScrollTrigger.refresh(true));
        observer.observe(root);
        return () => observer.disconnect();
      });
    },
    { scope },
  );

  useGSAP(
    () => {
      const root = scope.current;
      if (!root) return;
      // Not for touch or the keyboard, where nothing hovers.
      gsap.matchMedia().add(`${MOTION_OK} and (hover: hover) and (pointer: fine)`, () => {
        const cleanups = gsap.utils.toArray<HTMLElement>('[data-magnetic]', root).map((element) => {
          const moveX = gsap.quickTo(element, 'x', { duration: 0.4, ease: 'power3.out' });
          const moveY = gsap.quickTo(element, 'y', { duration: 0.4, ease: 'power3.out' });
          let box: DOMRect | undefined;
          const handleEnter = () => {
            box = element.getBoundingClientRect();
          };
          const handleMove = (event: PointerEvent) => {
            if (!box) return;
            moveX((event.clientX - box.left - box.width / 2) * 0.15);
            moveY((event.clientY - box.top - box.height / 2) * 0.25);
          };
          const handleLeave = () => {
            moveX(0);
            moveY(0);
          };
          element.addEventListener('pointerenter', handleEnter);
          element.addEventListener('pointermove', handleMove);
          element.addEventListener('pointerleave', handleLeave);
          return () => {
            element.removeEventListener('pointerenter', handleEnter);
            element.removeEventListener('pointermove', handleMove);
            element.removeEventListener('pointerleave', handleLeave);
          };
        });
        return () => cleanups.forEach((cleanup) => cleanup());
      });
    },
    { scope },
  );

  return <div ref={scope}>{children}</div>;
}
