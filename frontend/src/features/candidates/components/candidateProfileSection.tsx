'use client';

import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCandidate } from '../api/hooks/useCandidate';
import { CandidateProfileView } from './candidateProfileView';
import { InterviewStatusPanel } from './interviewStatusPanel';
import { InviteSection } from './inviteSection';

export function CandidateProfileSection({ candidateId }: { candidateId: string }) {
  const { data, error, refetch } = useCandidate(candidateId);
  const { can, canAccessModule } = usePermissions();

  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the candidate…">
      {(candidate) => {
        const isWaiting = candidate.status === 'added' || candidate.status === 'invited';
        return (
          <CandidateProfileView
            candidate={candidate}
            canEdit={can('candidates.update')}
            onOpenResume={() => toast.info('Resumes can be opened once file storage is connected.')}
            aside={
              isWaiting ? (
                can('candidates.invite') && <InviteSection candidate={candidate} />
              ) : (
                <InterviewStatusPanel candidate={candidate} canOpenReport={canAccessModule('reports')} />
              )
            }
          />
        );
      }}
    </AsyncContent>
  );
}
