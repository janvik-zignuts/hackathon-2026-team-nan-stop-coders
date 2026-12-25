'use client';

import { EllipsisIcon } from 'lucide-react';
import Link from 'next/link';
import type { ComponentProps, ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Skeleton } from '@/components/ui/skeleton';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';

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

/** The actions of one row behind a single button, for a table too narrow for them side by side. */
export function RowMenu({ label, children }: { label: string; children: ReactNode }) {
  return (
    <DropdownMenu>
      <Tooltip>
        <TooltipTrigger
          render={
            <DropdownMenuTrigger render={<Button type="button" variant="outline" size="icon" aria-label={label} />} />
          }
        >
          <EllipsisIcon aria-hidden />
        </TooltipTrigger>
        <TooltipContent>{label}</TooltipContent>
      </Tooltip>
      <DropdownMenuContent align="end" className="w-auto min-w-48">
        {children}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

type RowMenuItemProps = {
  /** Decoration: the text names the action. */
  icon: ReactNode;
  /** For an action that takes something away. */
  isDanger?: boolean;
  children: ReactNode;
} & ({ href: string; onClick?: never } | { href?: never; onClick: () => void });

/** With `href` it is a real link, so it can be opened in a new tab. */
export function RowMenuItem({ icon, isDanger = false, href, onClick, children }: RowMenuItemProps) {
  return (
    <DropdownMenuItem
      variant={isDanger ? 'destructive' : 'default'}
      className="min-h-11 gap-2 px-3"
      onClick={onClick}
      {...(href ? { render: <Link href={href} /> } : {})}
    >
      <span aria-hidden className="contents">
        {icon}
      </span>
      {children}
    </DropdownMenuItem>
  );
}

export function RowMenuSkeleton() {
  return <Skeleton className="size-11 rounded-full" />;
}
