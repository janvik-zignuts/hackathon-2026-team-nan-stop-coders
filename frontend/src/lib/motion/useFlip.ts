import { Flip } from 'gsap/Flip';
import { useRef, type RefObject } from 'react';

import { gsap, prefersReducedMotion, useGSAP } from './gsap';

gsap.registerPlugin(Flip);

/**
 * Glides elements from their old place and size to the new one after a change, and fades in the ones that are new.
 * Give each element in the scope a `data-flip-id`. Call the returned function just before the change; `key` is the
 * value that changes with it.
 */
export function useFlip(scope: RefObject<HTMLElement | null>, key: string) {
  const before = useRef<Flip.FlipState | null>(null);
  const getElements = () => scope.current?.querySelectorAll('[data-flip-id]') ?? [];

  useGSAP(
    () => {
      const state = before.current;
      before.current = null;
      const targets = getElements();
      if (!state || !targets.length) return;
      Flip.from(state, {
        targets,
        duration: 0.35,
        ease: 'power3.out',
        onEnter: (elements) =>
          gsap.from(elements, { opacity: 0, y: 8, duration: 0.3, ease: 'power2.out', clearProps: 'opacity,transform' }),
      });
    },
    { dependencies: [key] },
  );

  return () => {
    before.current = prefersReducedMotion() ? null : Flip.getState(getElements());
  };
}
