import Link from 'next/link';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';

type ReportUnavailableProps = {
  /** The API's status: 409 while the interview is not scored, 404 when there is no such report. */
  status: 404 | 409;
  candidateId: string;
};

export function ReportUnavailable({ status, candidateId }: ReportUnavailableProps) {
  const isWaiting = status === 409;
  return (
    <>
      <PageHeader title="Report" backLink={{ href: '/candidates', label: 'Back to candidates' }} />
      <EmptyState
        title={isWaiting ? 'The report is not ready yet' : 'We could not find this report'}
        description={
          isWaiting
            ? 'It appears here once the interview is finished and scored.'
            : 'The link may be wrong, or this candidate has not had an interview.'
        }
        actions={
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href={isWaiting ? `/candidates/${encodeURIComponent(candidateId)}` : '/candidates'} />}
          >
            {isWaiting ? 'Open the profile' : 'See all candidates'}
          </Button>
        }
      />
    </>
  );
}

/** The two answers that mean "no report", or undefined for any other error. */
export function getUnavailableStatus(error: unknown): 404 | 409 | undefined {
  const status = error instanceof Error && 'status' in error ? error.status : undefined;
  return status === 404 || status === 409 ? status : undefined;
}
