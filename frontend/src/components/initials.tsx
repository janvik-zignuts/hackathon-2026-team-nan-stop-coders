import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

export const getInitials = (name: string) =>
  name
    .split(' ')
    .map((part) => part[0])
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
