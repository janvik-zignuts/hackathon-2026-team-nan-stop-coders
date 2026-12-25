import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

/** List rows with a line between them. Give it `<li>` children. */
export function LineList({ as = 'ul', className, ...props }: ComponentProps<'ul'> & { as?: 'ul' | 'ol' }) {
  const Element = as as 'ul';
  return (
    <Element
      className={cn('divide-y [&>li]:py-3.5 [&>li:first-child]:pt-0 [&>li:last-child]:pb-0', className)}
      {...props}
    />
  );
}
