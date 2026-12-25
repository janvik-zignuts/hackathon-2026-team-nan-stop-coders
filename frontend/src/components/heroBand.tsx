'use client';

import { useRef, type ReactNode } from 'react';

import { gsap, prefersReducedMotion, useGSAP } from '@/lib/motion/gsap';
import { REVEAL_SELF } from '@/lib/motion/useRevealOnScroll';

type HeroBandProps = { title: string; description?: ReactNode; actions?: ReactNode; picture?: ReactNode };

/** The teal opening of a page. Its title is the page's h1. */
export function HeroBand({ title, description, actions, picture }: HeroBandProps) {
  const ref = useRef<HTMLElement>(null);

  useGSAP(
    () => {
      if (prefersReducedMotion()) return;
      gsap
        .timeline({ defaults: { duration: 0.6, ease: 'power3.out' } })
        .from('[data-hero-blob]', { scale: 0.4, duration: 0.9 })
        .from('[data-hero-text] > *', { opacity: 0, y: 20, stagger: 0.09, clearProps: 'opacity,transform' }, 0.05)
        .from('[data-hero-picture]', { opacity: 0, y: 28, clearProps: 'opacity,transform' }, 0.2);
    },
    { scope: ref },
  );

  return (
    <section
      ref={ref}
      {...REVEAL_SELF}
      className="relative isolate grid items-center gap-5 overflow-hidden rounded-xl bg-primary px-6 py-7 text-primary-foreground panel:px-10 panel:py-9 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-8 [&_:focus-visible]:outline-primary-foreground"
    >
      <span
        aria-hidden
        data-hero-blob
        className="absolute -top-27 -right-17 -z-10 size-65 rounded-full bg-primary-hover"
      />
      <div data-hero-text className="flex flex-col gap-4">
        <h1>{title}</h1>
        {description && <p className="text-lg">{description}</p>}
        {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
      </div>
      {picture && <div data-hero-picture>{picture}</div>}
    </section>
  );
}
