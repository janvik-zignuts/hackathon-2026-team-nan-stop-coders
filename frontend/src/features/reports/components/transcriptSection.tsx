'use client';

import Link from 'next/link';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';

import { useTranscript } from '../api/hooks/useTranscript';
import { downloadTranscript } from '../downloadTranscript';
import { useTranscriptFilters } from '../useTranscriptFilters';
import { getUnavailableStatus, ReportUnavailable } from './reportUnavailable';
import { TranscriptView } from './transcriptView';

export function TranscriptSection({ candidateId }: { candidateId: string }) {
  const { data, error, refetch } = useTranscript(candidateId);
  const { filters, setFilters, reset } = useTranscriptFilters();

  const unavailable = getUnavailableStatus(error);
  if (unavailable) return <ReportUnavailable status={unavailable} candidateId={candidateId} />;

  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the transcript…">
      {(transcript) =>
        transcript ? (
          <TranscriptView
            transcript={transcript}
            filters={filters}
            onFiltersChange={setFilters}
            onResetFilters={reset}
            onDownload={() => downloadTranscript(transcript)}
          />
        ) : (
          <>
            <PageHeader title="Full transcript" />
            <EmptyState
              title="No transcript for this interview"
              description="The report still has the scores and the reasons."
              actions={
                <Button
                  variant="outline"
                  nativeButton={false}
                  render={<Link href={`/reports/${encodeURIComponent(candidateId)}`} />}
                >
                  Back to the report
                </Button>
              }
            />
          </>
        )
      }
    </AsyncContent>
  );
}
