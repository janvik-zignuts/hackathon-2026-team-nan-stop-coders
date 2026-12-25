import Link from 'next/link';
import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

/** A link in or under text, with enough height to tap. For a main action, render a Button as a link. */
export function TextLink({ className, ...props }: ComponentProps<typeof Link>) {
  return (
    <Link
      {...props}
      className={cn(
        'inline-block py-2.5 font-bold text-primary underline underline-offset-4 hover:text-primary-hover',
        className,
      )}
    />
  );
}
