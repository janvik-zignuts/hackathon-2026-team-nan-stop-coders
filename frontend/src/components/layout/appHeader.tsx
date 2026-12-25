import type { ReactNode } from 'react';

type AppHeaderProps = {
  /** Left side, such as the logo on phones. */
  start?: ReactNode;
  /** Right side, such as the menu button and the profile menu. */
  end: ReactNode;
};

/** Floating top bar that matches the sidebar, and stays in view while the page scrolls. */
export function AppHeader({ start, end }: AppHeaderProps) {
  return (
    // The wrapper's background hides the page as it scrolls through the gap above the bar.
    // Same 12px inset as the floating sidebar, whose own padding already makes the gap between the two.
    <div className="sticky top-0 z-20 bg-background p-3 pb-0 md:pl-0 print:hidden">
      <header
        data-app-header
        className="flex min-h-16 items-center justify-between gap-3 rounded-2xl bg-card px-4 py-2 shadow-sm ring-1 ring-sidebar-border"
      >
        <div className="min-w-0">{start}</div>
        <div className="flex shrink-0 items-center gap-2">{end}</div>
      </header>
    </div>
  );
}
