import type { ComponentProps, ReactNode } from 'react';

import { cn } from '@/lib/utils';

type OptionCardProps = Omit<ComponentProps<'input'>, 'type' | 'children'> & {
  type?: 'checkbox' | 'radio';
  children: ReactNode;
  /** Quiet text under the label. */
  description?: ReactNode;
};

/** A checkbox or radio button as a whole row to click. `className` goes to the row, the rest to the input. */
export function OptionCard({ type = 'checkbox', children, description, className, ...props }: OptionCardProps) {
  return (
    <label
      className={cn(
        'flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border px-4 py-2.5 font-bold transition-colors has-checked:border-primary has-checked:bg-secondary has-disabled:cursor-not-allowed has-disabled:text-muted-foreground',
        className,
      )}
    >
      <input type={type} className="size-6 shrink-0 accent-primary" {...props} />
      <span className="min-w-0">
        {children}
        {description && <span className="block font-normal text-muted-foreground">{description}</span>}
      </span>
    </label>
  );
}
