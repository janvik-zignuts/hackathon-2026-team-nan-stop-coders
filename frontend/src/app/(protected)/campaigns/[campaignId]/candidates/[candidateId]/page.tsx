import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ApplicationProfileSection } from '@/features/campaignOps/components/applicationProfileSection';
import { InterviewResults } from '@/features/voiceInterviews/components/interviewResults';
import { InvitationPanel } from '@/features/voiceInterviews/components/invitationPanel';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Campaign candidate' };

type PageParams = Pick<PageProps<'/campaigns/[campaignId]/candidates/[candidateId]'>, 'params'>;

export default function CampaignCandidatePage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <CandidateEntry params={params} />
    </Suspense>
  );
}

async function CandidateEntry({ params }: PageParams) {
  const { candidateId } = await params;
  return (
    // The route's own rule is for campaigns. A person's details need this too: interviewers have only the second.
    <RouteGuard rule={{ anyPermission: ['candidates.read', 'candidates.review'] }}>
      <ApplicationProfileSection
        applicationId={candidateId}
        invitation={<InvitationPanel applicationId={candidateId} isInInterview />}
        interviewResults={<InterviewResults applicationId={candidateId} />}
      />
    </RouteGuard>
  );
}
