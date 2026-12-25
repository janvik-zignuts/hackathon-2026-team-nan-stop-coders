'use client';

import { EllipsisIcon, LogOutIcon, type LucideIcon } from 'lucide-react';
import Link from 'next/link';
import { useRef, type ReactNode } from 'react';

import { Logo } from '@/components/logo';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { useRevealOnScroll } from '@/lib/motion/useRevealOnScroll';
import { cn } from '@/lib/utils';

/** How many pages fit in the phone's bottom bar, beside More. */
const PHONE_TABS = 4;

export type AppShellNavItem = {
  href: string;
  label: string;
  /** Used in the phone's bottom bar, such as "Home". */
  shortLabel?: string;
  icon: LucideIcon;
};

type AppShellProps = {
  /** Shown under the logo, such as the organisation. */
  context: string;
  navItems: readonly AppShellNavItem[];
  currentHref?: string;
  /** `primary` is the teal menu of the platform team. */
  tone?: 'default' | 'primary';
  /** Bottom of the side menu, such as the credits left. */
  sideStatus?: ReactNode;
  /** Right side of the phone's top bar. */
  topStatus?: ReactNode;
  onLogout: () => void;
  isLoggingOut?: boolean;
  children: ReactNode;
};

const itemClass = 'flex min-h-11 w-full items-center gap-3 rounded-full px-4 text-left font-bold transition-colors';

/** Side menu on wide screens; top bar and bottom tabs on phones. */
export function AppShell({
  context,
  navItems,
  currentHref,
  tone = 'default',
  sideStatus,
  topStatus,
  onLogout,
  isLoggingOut = false,
  children,
}: AppShellProps) {
  const mainRef = useRef<HTMLElement>(null);
  useRevealOnScroll(mainRef);

  const isPrimary = tone === 'primary';
  const logoTone = isPrimary ? 'onPrimary' : 'default';
  const tabs = navItems.slice(0, PHONE_TABS);
  const moreItems = navItems.slice(PHONE_TABS);
  const isMoreCurrent = moreItems.some(({ href }) => href === currentHref);

  return (
    <div className="flex min-h-dvh flex-col panel:flex-row">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-3 focus:underline"
      >
        Skip to content
      </a>

      <aside
        className={cn(
          'sticky top-0 hidden h-dvh w-66 shrink-0 flex-col gap-7 overflow-y-auto border-r px-4.5 pt-7 pb-5 panel:flex print:hidden',
          isPrimary ? 'border-primary bg-primary text-primary-foreground' : 'bg-background',
        )}
      >
        <div className="px-2.5">
          <Logo tone={logoTone} className="text-[1.56rem]" />
          <p className="mt-1.5 text-sm break-words">{context}</p>
        </div>
        <nav aria-label="Main">
          <ul className="flex flex-col gap-1">
            {navItems.map(({ href, label, icon: Icon }) => {
              const isCurrent = href === currentHref;
              return (
                <li key={href}>
                  <Link
                    href={href}
                    aria-current={isCurrent ? 'page' : undefined}
                    className={cn(
                      itemClass,
                      isPrimary && 'focus-visible:outline-primary-foreground',
                      isPrimary && (isCurrent ? 'bg-sun text-sun-foreground' : 'hover:bg-primary-hover'),
                      !isPrimary && (isCurrent ? 'bg-sun-soft text-sun-foreground' : 'hover:bg-muted'),
                    )}
                  >
                    <Icon aria-hidden className="size-5 shrink-0" />
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className="mt-auto flex flex-col gap-3.5">
          {sideStatus && <div className="px-2.5">{sideStatus}</div>}
          <button
            type="button"
            disabled={isLoggingOut}
            onClick={onLogout}
            className={cn(
              itemClass,
              isPrimary ? 'hover:bg-primary-hover focus-visible:outline-primary-foreground' : 'hover:bg-muted',
            )}
          >
            <LogOutIcon aria-hidden className="size-5 shrink-0" />
            Log out
          </button>
        </div>
      </aside>

      <header
        className={cn(
          'flex items-center justify-between gap-3 border-b px-5 py-3 panel:hidden print:hidden',
          isPrimary && 'border-primary bg-primary text-primary-foreground',
        )}
      >
        <Logo tone={logoTone} className="text-[1.27rem]" />
        {topStatus}
      </header>

      <main
        ref={mainRef}
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-308 min-w-0 flex-1 flex-col gap-6 px-5 pt-6 pb-8 outline-none panel:gap-8 panel:px-10 panel:pt-9 panel:pb-14"
      >
        {children}
      </main>

      <nav
        aria-label="Main, phone"
        className="sticky bottom-0 z-10 flex border-t bg-background px-1 pt-1.5 pb-[max(0.625rem,env(safe-area-inset-bottom))] panel:hidden print:hidden"
      >
        {tabs.map(({ href, label, shortLabel, icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={href === currentHref ? 'page' : undefined}
            className="flex min-h-13 min-w-0 flex-auto rounded-md"
          >
            <TabContent icon={icon} label={shortLabel ?? label} isCurrent={href === currentHref} />
          </Link>
        ))}
        <DropdownMenu>
          <DropdownMenuTrigger className="flex min-h-13 min-w-0 flex-auto rounded-md">
            <TabContent icon={EllipsisIcon} label="More" isCurrent={isMoreCurrent} />
          </DropdownMenuTrigger>
          <DropdownMenuContent side="top" align="end" sideOffset={8} className="w-60 p-2">
            {moreItems.map(({ href, label, icon: Icon }) => (
              <DropdownMenuItem
                key={href}
                render={<Link href={href} aria-current={href === currentHref ? 'page' : undefined} />}
                className={cn(itemClass, 'text-base', href === currentHref && 'bg-sun-soft')}
              >
                <Icon aria-hidden className="size-5" />
                {label}
              </DropdownMenuItem>
            ))}
            <DropdownMenuItem disabled={isLoggingOut} onClick={onLogout} className={cn(itemClass, 'text-base')}>
              <LogOutIcon aria-hidden className="size-5" />
              Log out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </nav>
    </div>
  );
}

function TabContent({ icon: Icon, label, isCurrent }: { icon: LucideIcon; label: string; isCurrent: boolean }) {
  return (
    <span className="flex w-full flex-col items-center gap-0.5 px-0.5 py-1 text-sm leading-tight font-bold">
      <span className={cn('rounded-full px-3.5 py-[3px]', isCurrent && 'bg-sun-soft text-sun-foreground')}>
        <Icon aria-hidden className="size-5" />
      </span>
      {label}
    </span>
  );
}
