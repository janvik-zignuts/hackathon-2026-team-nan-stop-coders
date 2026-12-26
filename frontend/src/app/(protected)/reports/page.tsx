import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ReportListSection } from '@/features/reports/components/reportListSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';
import { REPORT_LIST_RULE } from '@/lib/rbac/routes';

export const metadata: Metadata = { title: 'Reports' };

export default function ReportsPage() {
  return (
    // The search, the filter and the page are read from the URL.
    <Suspense fallback={<p role="status">Loading reports…</p>}>
      <RouteGuard rule={REPORT_LIST_RULE}>
        <ReportListSection />
      </RouteGuard>
    </Suspense>
  );
}
