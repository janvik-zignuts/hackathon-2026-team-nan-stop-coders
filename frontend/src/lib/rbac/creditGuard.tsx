'use client';

import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState, type ReactNode } from 'react';

import { BrandLoader } from '@/components/brandLoader';

import { needsCredits } from './routes';
import { useCreditLock } from './useCreditLock';

/**
 * Sends the owner of an organisation without credits from a locked page to the one that buys them.
 * Use inside RouteGuard. A convenience, not a security check: the API decides what can start.
 */
export function CreditGuard({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { lockedHref, isPending, isFetching } = useCreditLock();

  const isLocked = lockedHref !== null;
  // A page that is already open stays open when the last credit is used, so unsaved work is not lost.
  const [openPath, setOpenPath] = useState<string | null>(null);
  const canOpen = !needsCredits(pathname) || (!isPending && !isLocked) || openPath === pathname;
  if (canOpen && openPath !== pathname) setOpenPath(pathname);

  // While credits are read again, such as right after a payment, the 0 in the cache can be out of date.
  const redirectTo = canOpen || isFetching ? null : lockedHref;

  useEffect(() => {
    if (redirectTo) router.replace(redirectTo);
  }, [redirectTo, router]);

  if (!canOpen) return <BrandLoader message="Checking your credits…" />;
  return children;
}
