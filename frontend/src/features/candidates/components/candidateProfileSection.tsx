'use client';

import { useEffect, useState, type ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Modal } from '@/components/modal';
import { PdfViewer } from '@/components/pdfViewer';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCandidate } from '../api/hooks/useCandidate';
import { useMatchAgain } from '../api/hooks/useMatchAgain';
import { useResumeMatch } from '../api/hooks/useResumeMatch';
import { useResumePdf } from '../api/hooks/useResumePdf';
import { isWithdrawn } from '../display';
import type { BackgroundJobStatus } from '../types';
import { CandidateProfileView } from './candidateProfileView';

type CandidateProfileSectionProps = {
  candidateId: string;
  /** While the person has no rounds: what is missing for an interview. */
  invitation?: ReactNode;
  interviewResults?: ReactNode;
  /** Once the person has rounds: the next steps, and how the rounds went. */
  hiringActions?: ReactNode;
  hiringProgress?: ReactNode;
};

export function CandidateProfileSection({
  candidateId,
  invitation,
  interviewResults,
  hiringActions,
  hiringProgress,
}: CandidateProfileSectionProps) {
  const { data, error, refetch } = useCandidate(candidateId);
  const match = useResumeMatch(candidateId, !!data?.has_resume);
  const matchAgain = useMatchAgain(candidateId);
  const [matchJobStatus, setMatchJobStatus] = useState<BackgroundJobStatus>('queued');
  const resumePdf = useResumePdf();
  const [pdfUrl, setPdfUrl] = useState('');
  // Frees the file when the pop-up closes, another one opens or the page is left.
  useEffect(() => () => URL.revokeObjectURL(pdfUrl), [pdfUrl]);
  const { can } = usePermissions();

  const startMatchAgain = () => {
    setMatchJobStatus('queued');
    matchAgain.mutate(setMatchJobStatus, { onError: ({ message }) => notify.danger(message) });
  };

  const openResume = () => {
    // Every request is recorded as someone opening the file, so none is sent for a file that cannot be shown.
    if (/\.docx$/i.test(match.data?.filename ?? '')) {
      notify.warning('Browsers cannot show Word files, so this resume cannot be viewed here.');
      return;
    }
    resumePdf.mutate(candidateId, {
      onSuccess: (pdf) => {
        if (pdf) setPdfUrl(URL.createObjectURL(pdf));
        else notify.warning('This resume cannot be shown here.');
      },
      onError: ({ message }) => notify.danger(message),
    });
  };

  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the candidate…">
      {(candidate) => (
        <>
          <CandidateProfileView
            candidate={candidate}
            match={match.data}
            matchError={match.error}
            onRetryMatch={() => void match.refetch()}
            onMatchAgain={can('candidates.update') && !isWithdrawn(candidate) ? startMatchAgain : undefined}
            matchJobStatus={matchAgain.isPending ? matchJobStatus : undefined}
            canEdit={can('candidates.update') && candidate.type === 'NORMAL' && !isWithdrawn(candidate)}
            isOpeningResume={resumePdf.isPending}
            onOpenResume={openResume}
            progress={candidate.has_interview ? hiringProgress : interviewResults}
            aside={!isWithdrawn(candidate) && (candidate.has_interview ? hiringActions : invitation)}
          />
          <Modal open={!!pdfUrl} onOpenChange={() => setPdfUrl('')} title={`Resume of ${candidate.name}`} size="xl">
            <PdfViewer url={pdfUrl} title={`Resume of ${candidate.name}`} className="h-[calc(100dvh-11rem)]" />
          </Modal>
        </>
      )}
    </AsyncContent>
  );
}
