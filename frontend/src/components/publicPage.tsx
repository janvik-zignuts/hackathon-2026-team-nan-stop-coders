import type { ReactNode } from 'react';

import { Logo } from '@/components/logo';
import { cn } from '@/lib/utils';

const WIDTHS = { default: 'max-w-250', wide: 'max-w-[105rem]' };

type PublicPageProps = {
  context?: ReactNode;
  /** `wide`: for a workspace with a code editor beside the text. */
  width?: keyof typeof WIDTHS;
  children: ReactNode;
};

/** The frame of the pages a candidate sees: no team account and no menu. */
export function PublicPage({ context, width = 'default', children }: PublicPageProps) {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b px-4 py-3 sm:px-6">
        <Logo />
        <strong className="min-w-0 wrap-break-word">{context}</strong>
      </header>
      <main
        className={cn('mx-auto flex w-full flex-1 flex-col gap-6 px-4 py-6 sm:gap-8 sm:px-6 sm:py-10', WIDTHS[width])}
      >
        {children}
      </main>
    </div>
  );
}
