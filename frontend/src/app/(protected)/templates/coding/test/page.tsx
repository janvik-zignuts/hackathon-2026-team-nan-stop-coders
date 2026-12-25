import type { Metadata } from 'next';

import { CodingTestSection } from '@/features/codingTests/components/codingTestSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Set up a coding test' };

export default function CodingTestPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.update'] }}>
      <CodingTestSection />
    </RouteGuard>
  );
}
