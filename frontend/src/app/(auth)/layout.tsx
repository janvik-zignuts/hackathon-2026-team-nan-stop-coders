import { Suspense } from 'react';

import { GuestGuard } from '@/lib/rbac/guestGuard';

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    // GuestGuard reads the URL, which is known only at request time.
    <Suspense
      fallback={
        <p role="status" className="p-8 text-center text-muted-foreground">
          Loading…
        </p>
      }
    >
      <GuestGuard>{children}</GuestGuard>
    </Suspense>
  );
}
