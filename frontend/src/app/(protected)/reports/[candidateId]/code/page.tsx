import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CodingReportSection } from '@/features/codingTests/components/codingReportSection';

export const metadata: Metadata = { title: 'Coding test' };

export default function CodingReportPage({ params }: PageProps<'/reports/[candidateId]/code'>) {
  return (
    // The open problem is read from the URL.
    <Suspense fallback={<p role="status">Loading the coding test…</p>}>
      <CodingReportEntry params={params} />
    </Suspense>
  );
}

async function CodingReportEntry({ params }: Pick<PageProps<'/reports/[candidateId]/code'>, 'params'>) {
  const { candidateId } = await params;
  return <CodingReportSection candidateId={candidateId} />;
}
