import { Suspense } from 'react';

import { BrandLoader } from '@/components/brandLoader';
import { AuthenticatedShell } from '@/features/auth/components/authenticatedShell';
import { CreditsBadge, CreditsSummary } from '@/features/organisation/components/creditsStatus';
import { RouteGuard } from '@/lib/rbac/routeGuard';

// Every page in this group needs a rule in `lib/rbac/routes.ts`. Without one, access is refused.
export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
  return (
    // The guard and the menu read the path, which is unknown at build time for pages such as /candidates/[candidateId].
    <Suspense fallback={<BrandLoader />}>
      <RouteGuard>
        <AuthenticatedShell organisationStatus={<CreditsSummary />} organisationBadge={<CreditsBadge />}>
          {children}
        </AuthenticatedShell>
      </RouteGuard>
    </Suspense>
  );
}
