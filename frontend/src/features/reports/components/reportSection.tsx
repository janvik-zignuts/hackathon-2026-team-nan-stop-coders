'use client';

import { AsyncContent } from '@/components/asyncContent';

import { useReport } from '../api/hooks/useReport';
import { useSaveDecision } from '../api/hooks/useSaveDecision';
import { getUnavailableStatus, ReportUnavailable } from './reportUnavailable';
import { ReportView } from './reportView';

export function ReportSection({ candidateId }: { candidateId: string }) {
  const { data, error, refetch } = useReport(candidateId);
  const saveDecision = useSaveDecision();

  const unavailable = getUnavailableStatus(error);
  if (unavailable) return <ReportUnavailable status={unavailable} candidateId={candidateId} />;

  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the report…">
      {(report) => (
        <ReportView
          report={report}
          onDecide={(input) => saveDecision.mutateAsync({ candidateId, input })}
          // The browser's print window saves as PDF. Replace it when the API makes the file.
          onDownload={() => window.print()}
        />
      )}
    </AsyncContent>
  );
}
