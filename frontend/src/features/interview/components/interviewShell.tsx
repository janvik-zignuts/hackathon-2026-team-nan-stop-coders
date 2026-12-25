import type { ReactNode } from 'react';

import { Logo } from '@/components/logo';

/** The page around every step before and after the call. */
export function InterviewShell({
  aside,
  children,
}: {
  /** Right side of the header. */ aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b px-5 py-4 sm:px-8">
        <Logo />
        {aside}
      </header>
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-5 py-8 sm:px-8 sm:py-10">{children}</main>
    </div>
  );
}
