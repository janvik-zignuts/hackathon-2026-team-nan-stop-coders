import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

/** The page width of the landing page: 1240px at most, with space at the sides. */
export function Container({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn('mx-auto w-full max-w-310 px-5 md:px-10', className)}>{children}</div>;
}

type LandingSectionProps = {
  /** The target of a link in the menu. */
  id?: string;
  /** The `id` of the title inside. It names the section for screen readers. */
  labelledBy: string;
  className?: string;
  children: ReactNode;
};

export function LandingSection({ id, labelledBy, className, children }: LandingSectionProps) {
  return (
    <section id={id} aria-labelledby={labelledBy} className={cn('scroll-mt-3 py-14 md:py-23', className)}>
      <Container>{children}</Container>
    </section>
  );
}

type SectionTitleProps = { id: string; className?: string; children: ReactNode };

// No cn(): it would take the custom text sizes for colours and drop them.
export function SectionTitle({ id, className = '', children }: SectionTitleProps) {
  return (
    <h2 id={id} data-reveal className={`text-section-sm md:text-section ${className}`}>
      {children}
    </h2>
  );
}

/** The larger text under a title. */
export function Lead({ children }: { children: ReactNode }) {
  return (
    <p data-reveal className="text-lg/normal md:text-xl/normal">
      {children}
    </p>
  );
}
