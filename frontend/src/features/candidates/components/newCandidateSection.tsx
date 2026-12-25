'use client';

import { useRouter } from 'next/navigation';

import { AsyncContent } from '@/components/asyncContent';

import { useCreateCandidate } from '../api/hooks/useCreateCandidate';
import { useOpenJobs } from '../api/hooks/useOpenJobs';
import { useReadResume } from '../api/hooks/useReadResume';
import { BLANK_CANDIDATE, toCreateInput } from '../schema';
import { CandidateForm } from './candidateForm';

export function NewCandidateSection() {
  const router = useRouter();
  const jobs = useOpenJobs();
  const readResume = useReadResume();
  const createCandidate = useCreateCandidate();

  return (
    <AsyncContent
      data={jobs.data}
      error={jobs.error}
      onRetry={() => void jobs.refetch()}
      loadingLabel="Loading the form…"
    >
      {(openJobs) => (
        <CandidateForm
          isNew
          defaultValues={BLANK_CANDIDATE}
          jobs={openJobs}
          isReading={readResume.isPending}
          onReadResume={readResume.mutateAsync}
          onSubmit={async (values) => {
            await createCandidate.mutateAsync(toCreateInput(values));
            router.push('/candidates');
          }}
          cancelHref="/candidates"
        />
      )}
    </AsyncContent>
  );
}
