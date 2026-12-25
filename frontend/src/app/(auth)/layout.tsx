import { cookies } from 'next/headers';
import { Suspense } from 'react';

import { BrandLoader } from '@/components/brandLoader';
import { SuperAdminNotice } from '@/features/auth/components/superAdminNotice';
import { SESSION_COOKIE } from '@/lib/auth/constants';
import { GuestGuard } from '@/lib/rbac/guestGuard';

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    // The cookie and the URL are known only at request time.
    <Suspense fallback={<BrandLoader />}>
      <GuestOnly>{children}</GuestOnly>
    </Suspense>
  );
}

async function GuestOnly({ children }: { children: React.ReactNode }) {
  const hasSessionCookie = (await cookies()).has(SESSION_COOKIE);
  return (
    <GuestGuard hasSessionCookie={hasSessionCookie} superAdminNotice={<SuperAdminNotice />}>
      {children}
    </GuestGuard>
  );
}
