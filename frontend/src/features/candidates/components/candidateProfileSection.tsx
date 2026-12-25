'use client';

import { useEffect, useState } from 'react';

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
import { CandidateProfileView } from './candidateProfileView';
import { InterviewComingSoon } from './interviewComingSoon';

export function CandidateProfileSection({ candidateId }: { candidateId: string }) {
  const { data, error, refetch } = useCandidate(candidateId);
  const match = useResumeMatch(candidateId, !!data?.has_resume);
  const matchAgain = useMatchAgain(candidateId);
  const resumePdf = useResumePdf();
  const [pdfUrl, setPdfUrl] = useState('');
  // Frees the file when the pop-up closes, another one opens or the page is left.
  useEffect(() => () => URL.revokeObjectURL(pdfUrl), [pdfUrl]);
  const { can } = usePermissions();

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
            onMatchAgain={
              can('candidates.update') && !isWithdrawn(candidate)
                ? () => matchAgain.mutate(undefined, { onError: ({ message }) => notify.danger(message) })
                : undefined
            }
            isMatchingAgain={matchAgain.isPending}
            canEdit={can('candidates.update') && candidate.type === 'NORMAL' && !isWithdrawn(candidate)}
            isOpeningResume={resumePdf.isPending}
            onOpenResume={openResume}
            aside={can('candidates.invite') && <InterviewComingSoon />}
          />
          <Modal open={!!pdfUrl} onOpenChange={() => setPdfUrl('')} title={`Resume of ${candidate.name}`} size="xl">
            <PdfViewer url={pdfUrl} title={`Resume of ${candidate.name}`} className="h-[calc(100dvh-11rem)]" />
          </Modal>
        </>
      )}
    </AsyncContent>
  );
}
