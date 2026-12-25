'use client';

import { useLenis } from 'lenis/react';
import { useRef, type ReactNode } from 'react';

import { gsap, MOTION_OK, playInView, ScrollTrigger, useGSAP } from '../motion';

/**
 * Scroll animation for the landing page. The sections stay server components and say what they want:
 * - `data-reveal`: rises into place when it scrolls into view
 * - `data-motion="bob"` and others (see motion.ts): plays once when it scrolls into view
 * - `data-parallax`: moves slower than the page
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
        playInView(root.querySelectorAll('[data-motion]:not([data-motion-own] *)'));

        gsap.utils.toArray<HTMLElement>('[data-parallax]', root).forEach((element) => {
          gsap.to(element, {
            yPercent: 35,
            scale: 1.15,
            ease: 'none',
            scrollTrigger: { trigger: element.parentElement, start: 'top top', end: 'bottom top', scrub: true },
          });
        });

        // Opening a question changes the page height, which moves everything below it.
        const observer = new ResizeObserver(() => ScrollTrigger.refresh(true));
        observer.observe(root);
        return () => observer.disconnect();
      });
    },
    { scope },
  );

  return <div ref={scope}>{children}</div>;
}
