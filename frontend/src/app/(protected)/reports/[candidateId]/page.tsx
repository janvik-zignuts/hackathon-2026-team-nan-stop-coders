import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ReportSection } from '@/features/reports/components/reportSection';
import { ReportSkeleton } from '@/features/reports/components/reportSkeleton';

export const metadata: Metadata = { title: 'Report' };

type PageParams = Pick<PageProps<'/reports/[candidateId]'>, 'params'>;

export default function ReportPage({ params }: PageParams) {
  return (
    // The open tab is read from the URL.
    <Suspense fallback={<ReportSkeleton />}>
      <ReportEntry params={params} />
    </Suspense>
  );
}

/** `candidateId` is the ID of an application, as everywhere in the app. */
async function ReportEntry({ params }: PageParams) {
  const { candidateId } = await params;
  return <ReportSection applicationId={candidateId} />;
}
