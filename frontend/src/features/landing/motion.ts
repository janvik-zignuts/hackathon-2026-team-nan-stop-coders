import { useGSAP } from '@gsap/react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(useGSAP, ScrollTrigger);

export { gsap, ScrollTrigger, useGSAP };

export const MOTION_OK = '(prefers-reduced-motion: no-preference)';

/**
 * What `data-motion="…"` does to an element, once, when it scrolls into view.
 * Each one ends where the markup already is, and within 5 seconds (design.md, section 5).
 */
const MOTIONS = {
  bob: (el, vars) => gsap.to(el, { y: -6, duration: 0.8, ease: 'sine.inOut', repeat: 3, yoyo: true, ...vars }),
  tilt: (el, vars) =>
    gsap.to(el, {
      rotation: -9,
      transformOrigin: '50% 50%',
      duration: 0.7,
      ease: 'sine.inOut',
      repeat: 3,
      yoyo: true,
      ...vars,
    }),
  beat: (el, vars) =>
    gsap.to(el, {
      scale: 1.1,
      transformOrigin: '50% 50%',
      duration: 0.45,
      ease: 'sine.inOut',
      repeat: 5,
      yoyo: true,
      ...vars,
    }),
  spin: (el, vars) =>
    gsap.from(el, { rotation: -180, transformOrigin: '50% 50%', duration: 2.4, ease: 'power2.inOut', ...vars }),
  scan: (el, vars) => gsap.to(el, { y: 62, duration: 1.6, ease: 'sine.inOut', repeat: 1, yoyo: true, ...vars }),
  pop: (el, vars) =>
    gsap.from(el, { scale: 0.85, transformOrigin: '50% 50%', duration: 0.45, ease: 'back.out(2)', ...vars }),
  // Needs pathLength={100} and strokeDasharray={100}.
  draw: (el, vars) => gsap.from(el, { attr: { 'stroke-dashoffset': 100 }, duration: 1.1, ease: 'power2.out', ...vars }),
  // Needs pathLength={100} and strokeDasharray="<score> 100".
  ring: (el, vars) =>
    gsap.from(el, { attr: { 'stroke-dasharray': '0 100' }, duration: 1.4, ease: 'power3.out', ...vars }),
  count: (el, vars) =>
    gsap.from(el, { textContent: 0, snap: { textContent: 1 }, duration: 1.4, ease: 'power3.out', ...vars }),
  grow: (el, vars) =>
    gsap.from(el, { scaleX: 0, transformOrigin: '0% 50%', duration: 0.9, ease: 'power3.out', ...vars }),
} satisfies Record<string, (el: Element, vars: gsap.TweenVars) => gsap.core.Tween>;

export type MotionName = keyof typeof MOTIONS;

/** These start from another look, so on an element that is already on screen they would make it blink. */
const ENTRANCES: readonly MotionName[] = ['spin', 'pop', 'draw', 'ring', 'count', 'grow'];

const isMotionName = (name: string | null): name is MotionName => name !== null && name in MOTIONS;

type PlayOptions = {
  /** For the first load: entrances of what the visitor already sees are left out. */
  keepVisible?: boolean;
};

/** Sets up the `data-motion` of these elements. Call it inside `useGSAP`, which also cleans it up. */
export function playInView(elements: Iterable<Element>, { keepVisible = false }: PlayOptions = {}) {
  for (const element of elements) {
    const name = element.getAttribute('data-motion');
    if (!isMotionName(name)) continue;
    // The whole picture is the trigger, so that its parts start together.
    const trigger = element.closest('svg') ?? element.parentElement ?? element;
    if (keepVisible && ENTRANCES.includes(name) && trigger.getBoundingClientRect().top < window.innerHeight) continue;
    MOTIONS[name](element, { scrollTrigger: { trigger, start: 'top 85%', once: true } });
  }
}
