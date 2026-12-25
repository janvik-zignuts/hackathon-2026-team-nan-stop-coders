import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

/** "Acme Pay" gives "AP". */
export const getInitials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join('');

/** A yellow circle for initials or a number. Hidden from screen readers: put the full text beside it. */
export function Initials({ className, ...props }: ComponentProps<'span'>) {
  return (
    <span
      aria-hidden
      className={cn(
        'grid size-11 shrink-0 place-items-center rounded-full bg-sun font-extrabold text-sun-foreground',
        className,
      )}
      {...props}
    />
  );
}
