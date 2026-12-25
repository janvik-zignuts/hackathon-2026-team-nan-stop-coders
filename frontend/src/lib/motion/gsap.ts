import { useGSAP } from '@gsap/react';
import gsap from 'gsap';

gsap.registerPlugin(useGSAP);

export { gsap, useGSAP };

/** Check this before hiding anything that an animation would show again. */
export const prefersReducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Marks what an animation may have hidden. `globals.css` shows it when the page is printed. */
export const REVEAL_ATTRIBUTE = 'data-reveal';
