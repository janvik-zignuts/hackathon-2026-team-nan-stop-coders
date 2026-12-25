import type { ComponentProps } from 'react';

import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';
import { cn } from '@/lib/utils';

/** Main content with a narrower side column. Give it two children; they stack on small screens. */
export function SplitLayout({ className, ...props }: ComponentProps<'div'>) {
  return (
    <div
      {...REVEAL_GROUP}
      className={cn(
        'grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] lg:gap-8',
        className,
      )}
      {...props}
    />
  );
}
