import type { RefObject } from 'react';

import { gsap, prefersReducedMotion, REVEAL_ATTRIBUTE, useGSAP } from './gsap';

/**
 * Animates an element from these values to its normal look, once, when it comes into view.
 * The values are read on mount only. Give the names of the animated properties, so they are cleared afterwards.
 */
export function useAnimateInView(ref: RefObject<Element | null>, from: gsap.TweenVars, properties: string) {
  useGSAP(() => {
    const element = ref.current;
    if (!element || prefersReducedMotion()) return;

    element.setAttribute(REVEAL_ATTRIBUTE, '');
    const tween = gsap.from(element, { ease: 'power2.out', ...from, clearProps: properties, paused: true });
    const observer = new IntersectionObserver((entries) => {
      if (!entries.some(({ isIntersecting }) => isIntersecting)) return;
      observer.disconnect();
      tween.play();
    });
    // The parent, because the element itself can start with no size.
    observer.observe(element.parentElement ?? element);
    return () => observer.disconnect();
  });
}
