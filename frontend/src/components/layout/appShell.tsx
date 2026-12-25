import Link from 'next/link';
import type { ReactNode } from 'react';

import { Logo } from '@/components/logo';
import { cn } from '@/lib/utils';

type AppShellProps = {
  /** Shown beside the product name, such as the organisation. */
  context: string;
  navItems: readonly { href: string; label: string }[];
  currentHref?: string;
  /** Right side of the header: the user and account actions. */
  account: ReactNode;
  children: ReactNode;
};

/** Header, navigation and main area for signed-in pages. */
export function AppShell({ context, navItems, currentHref, account, children }: AppShellProps) {
  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-3 focus:underline"
      >
        Skip to content
      </a>
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b bg-card px-4 py-3 md:px-6">
        <p className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <Logo />
          <span className="text-sm text-muted-foreground">{context}</span>
        </p>
        {account}
      </header>
      <div className="flex flex-1 flex-col md:flex-row">
        <nav aria-label="Main" className="border-b bg-card p-3 md:w-56 md:shrink-0 md:border-e md:border-b-0">
          <ul className="flex flex-wrap gap-1 md:flex-col">
            {navItems.map(({ href, label }) => {
              const isCurrent = href === currentHref;
              return (
                <li key={href}>
                  <Link
                    href={href}
                    aria-current={isCurrent ? 'page' : undefined}
                    className={cn(
                      'flex min-h-11 items-center rounded-full px-4 font-bold transition-colors',
                      isCurrent ? 'bg-sun-soft text-sun-foreground' : 'hover:bg-muted',
                    )}
                  >
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <main id="main-content" tabIndex={-1} className="flex min-w-0 flex-1 flex-col gap-6 p-4 outline-none md:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
