import type { Metadata } from 'next';

import { TranscriptSection } from '@/features/reports/components/transcriptSection';

export const metadata: Metadata = { title: 'Transcript' };

export default async function TranscriptPage({ params }: PageProps<'/reports/[candidateId]/transcript'>) {
  const { candidateId } = await params;
  return <TranscriptSection key={candidateId} candidateId={candidateId} />;
}
