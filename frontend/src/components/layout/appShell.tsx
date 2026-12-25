'use client';

import { useRef, useState, type CSSProperties, type ReactNode } from 'react';

import { AppSidebar, type SidebarItem } from '@/components/layout/appSidebar';
import { Logo } from '@/components/logo';
import { SidebarProvider, SidebarTrigger } from '@/components/ui/sidebar';
import { useRevealOnScroll } from '@/lib/motion/useRevealOnScroll';

type AppShellProps = {
  /** Shown under the product name, such as the organisation. */
  context: string;
  navItems: readonly SidebarItem[];
  currentHref?: string;
  /** Bottom of the sidebar: the user and account actions. */
  account: ReactNode;
  /** Beside the menu button on phones, such as the credits left. */
  topStatus?: ReactNode;
  /** Off where blocks must not move, such as data screens that load behind a skeleton. */
  hasEntrances?: boolean;
  children: ReactNode;
};

const SIZES = { '--sidebar-width': '18rem', '--sidebar-width-icon': '4.5rem' } as CSSProperties;

// `SidebarProvider` saves this cookie but does not read it. The shell only renders in the browser, after the
// access check, so reading it here cannot cause a hydration mismatch.
const wasCollapsed = () => typeof document !== 'undefined' && /(^|; )sidebar_state=false(;|$)/.test(document.cookie);

/** Sidebar and main area for signed-in pages. */
export function AppShell({
  context,
  navItems,
  currentHref,
  account,
  topStatus,
  hasEntrances = true,
  children,
}: AppShellProps) {
  const [defaultOpen] = useState(() => !wasCollapsed());
  const mainRef = useRef<HTMLElement>(null);
  useRevealOnScroll(mainRef, hasEntrances);

  return (
    <SidebarProvider defaultOpen={defaultOpen} style={SIZES} className="flex-col md:flex-row">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-3 focus:underline"
      >
        Skip to content
      </a>
      <AppSidebar items={navItems} currentHref={currentHref} subtitle={context} footer={account} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b bg-card px-4 py-2 md:hidden print:hidden">
          <Logo />
          <div className="flex items-center gap-3">
            {topStatus}
            <SidebarTrigger aria-label="Open menu" />
          </div>
        </header>
        <main
          ref={mainRef}
          id="main-content"
          tabIndex={-1}
          className="mx-auto flex w-full max-w-308 min-w-0 flex-1 flex-col gap-6 p-4 outline-none md:p-8"
        >
          {children}
        </main>
      </div>
    </SidebarProvider>
  );
}
