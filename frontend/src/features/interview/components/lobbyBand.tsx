import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

/** The teal block of the screens before the call. */
export function LobbyBand({ className, children, ...props }: ComponentProps<'section'>) {
  return (
    <section
      className={cn(
        'relative isolate overflow-hidden rounded-xl bg-primary text-primary-foreground [&_:focus-visible]:outline-primary-foreground',
        className,
      )}
      {...props}
    >
      <span aria-hidden className="absolute -top-27 -right-17 -z-10 size-65 rounded-full bg-primary-hover" />
      {children}
    </section>
  );
}
