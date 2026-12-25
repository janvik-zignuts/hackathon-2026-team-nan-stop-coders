'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';

import { useCreateCandidate } from '../api/hooks/useCreateCandidate';
import { useOpenJobs } from '../api/hooks/useOpenJobs';
import { useReadResume } from '../api/hooks/useReadResume';
import type { CandidateInput } from '../schema';
import type { Candidate } from '../types';
import { CandidateForm } from './candidateForm';
import { CandidateSavedPanel } from './candidateSavedPanel';

const BLANK: CandidateInput = {
  job: '',
  resumeFile: null,
  resumeDetails: null,
  linkedin: '',
  site: '',
  name: '',
  email: '',
  phone: '',
  city: '',
  skills: [],
  experience: '',
  notice: '',
  role: '',
  company: '',
  source: '',
  note: '',
  hasAgreed: false,
};

export function NewCandidateSection() {
  const jobs = useOpenJobs();
  const readResume = useReadResume();
  const createCandidate = useCreateCandidate();
  const [saved, setSaved] = useState<Candidate | null>(null);

  if (saved) {
    return (
      <CandidateSavedPanel
        title={`${saved.name} is added`}
        description="Nothing is sent yet. Open the profile to check the match and send the interview link."
        profileHref={`/candidates/${saved.id}`}
        againLabel="Add another"
        onAgain={() => setSaved(null)}
      />
    );
  }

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
          defaultValues={BLANK}
          jobs={openJobs}
          isReading={readResume.isPending}
          onReadResume={readResume.mutateAsync}
          onSubmit={async (values) => setSaved(await createCandidate.mutateAsync(values))}
          cancelHref="/candidates"
        />
      )}
    </AsyncContent>
  );
}
