import type { ComponentProps, ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';

/** The buttons of one table row. */
export function RowActions({ children }: { children: ReactNode }) {
  return <div className="flex justify-end gap-2">{children}</div>;
}

type RowActionProps = Omit<ComponentProps<typeof Button>, 'variant' | 'size'> & {
  /** Decoration: the text names the action. */
  icon: ReactNode;
  /** For an action that takes something away. */
  isDanger?: boolean;
};

export function RowAction({ icon, isDanger = false, className, children, ...props }: RowActionProps) {
  return (
    <Button
      type="button"
      variant={isDanger ? 'outline-destructive' : 'outline'}
      size="sm"
      className={className}
      {...props}
    >
      <span aria-hidden className="contents">
        {icon}
      </span>
      {children}
    </Button>
  );
}

export function RowActionsSkeleton() {
  return (
    <RowActions>
      <Skeleton className="h-9 w-28 rounded-full" />
      <Skeleton className="h-9 w-24 rounded-full" />
    </RowActions>
  );
}
