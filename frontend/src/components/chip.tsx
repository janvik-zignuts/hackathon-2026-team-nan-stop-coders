import { XIcon } from 'lucide-react';
import type { ComponentProps, ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

const TONES = {
  default: 'bg-muted',
  success: 'bg-success text-success-foreground',
  sun: 'bg-sun-soft text-sun-foreground',
  warning: 'bg-warning text-warning-foreground',
} as const;

type ChipProps = ComponentProps<'span'> & {
  tone?: keyof typeof TONES;
  /** Small text after the name, such as "Added by you". */
  note?: ReactNode;
} & ({ onRemove?: undefined; removeLabel?: undefined } | { onRemove: () => void; removeLabel: string });

/** A short label, with a remove button when `onRemove` is set. */
export function Chip({ tone = 'default', note, onRemove, removeLabel, className, children, ...props }: ChipProps) {
  return (
    <span
      className={cn(
        'inline-flex max-w-full items-center gap-1.5 rounded-sm font-bold',
        onRemove ? 'min-h-9 py-1 pr-1 pl-3' : 'px-2.5 py-1',
        TONES[tone],
        className,
      )}
      {...props}
    >
      {children}
      {note && <span className="text-sm font-normal">{note}</span>}
      {onRemove && (
        <Button
          type="button"
          variant="ghost"
          size="icon-xs"
          aria-label={removeLabel}
          onClick={onRemove}
          className="text-current hover:bg-background hover:text-current"
        >
          <XIcon aria-hidden />
        </Button>
      )}
    </span>
  );
}
