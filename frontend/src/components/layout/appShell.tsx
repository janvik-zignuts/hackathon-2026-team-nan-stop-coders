'use client';

import { useRef, useState, type CSSProperties, type ReactNode } from 'react';

import { AppHeader } from '@/components/layout/appHeader';
import { AppSidebar, type SidebarItem } from '@/components/layout/appSidebar';
import { BackButton } from '@/components/layout/backButton';
import { Logo } from '@/components/logo';
import { SidebarProvider, SidebarTrigger } from '@/components/ui/sidebar';
import { useRevealOnScroll } from '@/lib/motion/useRevealOnScroll';
import type { ParentPage } from '@/lib/navigation/getParentPage';

type AppShellProps = {
  navItems: readonly SidebarItem[];
  currentHref?: string;
  /** The page above this one, on nested pages. */
  parentPage?: ParentPage;
  /** Bottom of the sidebar. */
  sidebarFooter?: ReactNode;
  /** Right end of the header, such as the profile menu. */
  account: ReactNode;
  /** In the header on phones, such as the credits left. */
  topStatus?: ReactNode;
  /** Off where blocks must not move, such as data screens that load behind a skeleton. */
  hasEntrances?: boolean;
  children: ReactNode;
};

const SIZES = { '--sidebar-width': '18rem', '--sidebar-width-icon': '4.5rem' } as CSSProperties;

// `SidebarProvider` saves this cookie but does not read it. The shell only renders in the browser, after the
// access check, so reading it here cannot cause a hydration mismatch.
const wasCollapsed = () => typeof document !== 'undefined' && /(^|; )sidebar_state=false(;|$)/.test(document.cookie);

/** Sidebar, header and main area for signed-in pages. */
export function AppShell({
  navItems,
  currentHref,
  parentPage,
  sidebarFooter,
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
      <AppSidebar items={navItems} currentHref={currentHref} footer={sidebarFooter} />
      <div className="flex min-w-0 flex-1 flex-col">
        <AppHeader
          // On phones the back button takes the logo's place.
          start={
            parentPage ? (
              <BackButton {...parentPage} />
            ) : (
              <Logo className="md:hidden" wordmarkClassName="max-[27rem]:sr-only" />
            )
          }
          end={
            <>
              {topStatus && <div className="md:hidden">{topStatus}</div>}
              <SidebarTrigger aria-label="Open menu" className="md:hidden" />
              {account}
            </>
          }
        />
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
