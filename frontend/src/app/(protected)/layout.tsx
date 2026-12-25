import { AuthenticatedShell } from '@/features/auth/components/authenticatedShell';
import { RouteGuard } from '@/lib/rbac/routeGuard';

// Every page in this group needs a rule in `lib/rbac/routes.ts`. Without one, access is refused.
export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
  return (
    <RouteGuard>
      <AuthenticatedShell>{children}</AuthenticatedShell>
    </RouteGuard>
  );
}
