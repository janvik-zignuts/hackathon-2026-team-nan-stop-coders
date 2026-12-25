import type { ReactNode } from 'react';

import { Logo } from '@/components/logo';

/** The frame of the pages a candidate sees: no team account and no menu. */
export function PublicPage({ context, children }: { context?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b px-4 py-3 sm:px-6">
        <Logo />
        <strong className="min-w-0 wrap-break-word">{context}</strong>
      </header>
      <main className="mx-auto flex w-full max-w-250 flex-1 flex-col gap-6 px-4 py-6 sm:gap-8 sm:px-6 sm:py-10">
        {children}
      </main>
    </div>
  );
}
