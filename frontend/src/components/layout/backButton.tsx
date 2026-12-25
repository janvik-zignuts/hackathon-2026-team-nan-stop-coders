import { ArrowLeftIcon } from 'lucide-react';
import Link from 'next/link';

import { buttonVariants } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

/**
 * The way to the page above, in the workspace header and on the signed-out pages. Borderless.
 * It stays a link, and phones show the arrow alone, with its name in a tooltip.
 */
export function BackButton({ href, label }: { href: string; label: string }) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Link
            href={href}
            // The negative margin makes the space beside the pill equal the space above and below it.
            className={cn(buttonVariants({ variant: 'ghost' }), '-ml-1.5 gap-2 px-3 max-sm:w-11 max-sm:px-0')}
          />
        }
      >
        <ArrowLeftIcon
          aria-hidden="true"
          className="transition-transform motion-safe:group-hover/button:-translate-x-0.5"
        />
        <span className="max-sm:sr-only">{label}</span>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="sm:hidden">
        {label}
      </TooltipContent>
    </Tooltip>
  );
}
