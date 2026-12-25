import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CandidateProfileSection } from '@/features/candidates/components/candidateProfileSection';
import { InterviewResults } from '@/features/voiceInterviews/components/interviewResults';
import { InvitationPanel } from '@/features/voiceInterviews/components/invitationPanel';

export const metadata: Metadata = { title: 'Candidate' };

type PageParams = Pick<PageProps<'/candidates/[candidateId]'>, 'params'>;

export default function CandidatePage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <CandidateEntry params={params} />
    </Suspense>
  );
}

async function CandidateEntry({ params }: PageParams) {
  const { candidateId } = await params;
  return (
    <CandidateProfileSection
      candidateId={candidateId}
      invitation={<InvitationPanel applicationId={candidateId} />}
      interviewResults={<InterviewResults applicationId={candidateId} />}
    />
  );
}
