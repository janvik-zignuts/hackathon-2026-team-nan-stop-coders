'use client';

import { useState } from 'react';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCandidate } from '../api/hooks/useCandidate';
import { useCheckScreens } from '../api/hooks/useCheckScreens';
import { useScreenSetup } from '../api/hooks/useScreenSetup';
import { useStartInterview } from '../api/hooks/useStartInterview';
import { ScreenSetupView } from './screenSetupView';

export function ScreenSetupSection({ candidateId }: { candidateId: string }) {
  const candidate = useCandidate(candidateId);
  const setup = useScreenSetup(candidateId);
  const checkScreens = useCheckScreens(candidateId);
  const startInterview = useStartInterview();
  const { can } = usePermissions();
  const [copyMessage, setCopyMessage] = useState('');

  const copyCode = async (code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopyMessage('Code copied.');
    } catch {
      setCopyMessage('Could not copy. Type the code instead.');
    }
  };

  return (
    <AsyncContent
      data={candidate.data && setup.data && { candidate: candidate.data, setup: setup.data }}
      error={candidate.error ?? setup.error}
      onRetry={() => void Promise.all([candidate.refetch(), setup.refetch()])}
      loadingLabel="Loading the computers…"
    >
      {(data) => (
        <ScreenSetupView
          {...data}
          copyMessage={copyMessage}
          onCopyCode={() => void copyCode(data.setup.code)}
          onCheck={() => checkScreens.mutate(undefined, { onError: (error) => toast.error(error.message) })}
          isChecking={checkScreens.isPending}
          onTestSound={({ number, interviewer }) =>
            toast.success(`Test sound sent to computer ${number}, ${interviewer}.`)
          }
          onStart={
            can('candidates.invite')
              ? () => startInterview.mutate(candidateId, { onError: (error) => toast.error(error.message) })
              : undefined
          }
          isStarting={startInterview.isPending}
        />
      )}
    </AsyncContent>
  );
}
