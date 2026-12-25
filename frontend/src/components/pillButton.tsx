import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

type PillButtonProps = Omit<ComponentProps<'button'>, 'aria-pressed'> & { pressed?: boolean };

/** A rounded choice. Set `pressed` for a toggle; leave it out for a plain action. */
export function PillButton({ pressed, className, ...props }: PillButtonProps) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      className={cn(
        'inline-flex min-h-11 items-center gap-2 rounded-full border px-4 text-left leading-tight font-bold transition-colors disabled:cursor-not-allowed disabled:border-border disabled:bg-muted disabled:text-muted-foreground [&_svg]:size-5 [&_svg]:shrink-0',
        pressed ? 'border-primary bg-primary text-primary-foreground' : 'border-input bg-background hover:bg-muted',
        className,
      )}
      {...props}
    />
  );
}
