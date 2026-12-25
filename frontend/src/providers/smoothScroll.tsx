'use client';

import 'lenis/dist/lenis.css';

import type { LenisOptions } from 'lenis';
import { ReactLenis } from 'lenis/react';

/** An open dialog or menu locks the page through the overflow of `body` or `html`. */
const isPageLocked = () =>
  [document.documentElement, document.body].some((element) => /hidden|clip/.test(getComputedStyle(element).overflowY));

// Lenis turns its own easing off for people who prefer reduced motion.
const OPTIONS: LenisOptions = {
  // Links to a section of the same page scroll there smoothly.
  anchors: true,
  // Menus, dialogs and tables with their own scrollbar keep it.
  allowNestedScroll: true,
  // A new page starts at the top, even when the old one was still moving.
  stopInertiaOnNavigate: true,
  // Without this, the wheel would move the page behind an open dialog.
  virtualScroll: () => !isPageLocked(),
};

/** Smooth wheel scrolling for the whole app. Touch and keyboard scrolling stay native. Mounted once in AppProviders. */
export function SmoothScroll() {
  return <ReactLenis root options={OPTIONS} />;
}
