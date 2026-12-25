import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ReportSection } from '@/features/reports/components/reportSection';

export const metadata: Metadata = { title: 'Report' };

type PageParams = Pick<PageProps<'/reports/[candidateId]'>, 'params'>;

export default function ReportPage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <ReportEntry params={params} />
    </Suspense>
  );
}

/** `candidateId` is the application's ID, as on the other candidate pages. */
async function ReportEntry({ params }: PageParams) {
  const { candidateId } = await params;
  return <ReportSection candidateId={candidateId} />;
}
