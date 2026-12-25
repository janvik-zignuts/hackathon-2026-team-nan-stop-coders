import type { RefObject } from 'react';

import { gsap, prefersReducedMotion, REVEAL_ATTRIBUTE, useGSAP } from './gsap';

/** On a layout whose children should follow one another instead of moving as one block. */
export const REVEAL_GROUP = { 'data-reveal-group': '' };
/** On a block that has its own entrance. */
export const REVEAL_SELF = { 'data-reveal-self': '' };

/** The element, or the children of the group that it is or that it only wraps, such as a form around a layout. */
function getTargets(element: HTMLElement): Element[] {
  let inner: Element = element;
  while (!inner.matches('[data-reveal-group]') && inner.childElementCount === 1 && inner.firstElementChild) {
    inner = inner.firstElementChild;
  }
  return inner.matches('[data-reveal-group]') ? [...inner.children] : [element];
}

/**
 * Fades in every block of a container as it comes into view, once. Blocks that arrive later, such as a page
 * change or loaded data, are included, so the screens inside need no animation code.
 * Uses IntersectionObserver and not ScrollTrigger: positions measured early are wrong after data loads,
 * which would leave blocks hidden.
 */
export function useRevealOnScroll(ref: RefObject<HTMLElement | null>, isEnabled = true) {
  useGSAP((_context, contextSafe) => {
    const container = ref.current;
    if (!isEnabled || !container || !contextSafe || prefersReducedMotion()) return;

    const show = contextSafe((elements: Element[]) => {
      gsap.to(elements, {
        opacity: 1,
        y: 0,
        duration: 0.5,
        ease: 'power2.out',
        stagger: 0.07,
        clearProps: 'opacity,transform',
      });
    });
    const inView = new IntersectionObserver((entries) => {
      const elements = entries.filter(({ isIntersecting }) => isIntersecting).map(({ target }) => target);
      if (!elements.length) return;
      elements.forEach((element) => inView.unobserve(element));
      show(elements);
    });

    const hide = contextSafe((nodes: Iterable<Node>) => {
      for (const node of nodes) {
        if (!(node instanceof HTMLElement) || node.matches('[data-reveal-self]')) continue;
        for (const target of getTargets(node)) {
          target.setAttribute(REVEAL_ATTRIBUTE, '');
          gsap.set(target, { opacity: 0, y: 16 });
          inView.observe(target);
        }
      }
    });

    hide(container.children);
    // Runs before the browser paints, so a new block is never seen in its place first.
    const added = new MutationObserver((records) => records.forEach(({ addedNodes }) => hide(addedNodes)));
    added.observe(container, { childList: true });

    return () => {
      added.disconnect();
      inView.disconnect();
    };
  });
}
