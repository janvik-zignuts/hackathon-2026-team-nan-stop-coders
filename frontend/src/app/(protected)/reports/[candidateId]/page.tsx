import type { Metadata } from 'next';

import { ReportSection } from '@/features/reports/components/reportSection';

export const metadata: Metadata = { title: 'Report' };

export default async function ReportPage({ params }: PageProps<'/reports/[candidateId]'>) {
  const { candidateId } = await params;
  return <ReportSection key={candidateId} candidateId={candidateId} />;
}
