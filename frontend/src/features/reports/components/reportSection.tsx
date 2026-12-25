'use client';

import { AsyncContent } from '@/components/asyncContent';

import { useReport } from '../api/hooks/useReport';
import { getUnavailableStatus, ReportUnavailable } from './reportUnavailable';
import { ReportProgress } from './reportProgress';
import { ReportView } from './reportView';

export function ReportSection({ candidateId }: { candidateId: string }) {
  const { data, error, refetch } = useReport(candidateId);

  const unavailable = getUnavailableStatus(error);
  if (unavailable) return <ReportUnavailable status={unavailable} candidateId={candidateId} />;

  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the report…">
      {(report) =>
        report.state === 'ready' ? (
          <ReportView key={report.id} report={report} onPrint={() => window.print()} />
        ) : (
          <ReportProgress report={report} />
        )
      }
    </AsyncContent>
  );
}
