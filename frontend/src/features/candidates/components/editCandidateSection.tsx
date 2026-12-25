'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';

import { useCandidate } from '../api/hooks/useCandidate';
import { useOpenJobs } from '../api/hooks/useOpenJobs';
import { useReadResume } from '../api/hooks/useReadResume';
import { useUpdateCandidate } from '../api/hooks/useUpdateCandidate';
import { formatAdded } from '../display';
import type { CandidateInput } from '../schema';
import type { Candidate } from '../types';
import { CandidateForm } from './candidateForm';
import { CandidateSavedPanel } from './candidateSavedPanel';

const toInput = (candidate: Candidate): CandidateInput => ({
  job: candidate.job,
  resumeFile: candidate.resumeFile,
  resumeDetails: candidate.resumeDetails,
  linkedin: candidate.linkedin,
  site: candidate.site,
  name: candidate.name,
  email: candidate.email,
  phone: candidate.phone,
  city: candidate.city,
  skills: candidate.skills,
  experience: candidate.experience,
  notice: candidate.notice,
  role: candidate.role,
  company: candidate.company,
  source: candidate.source,
  note: candidate.note,
  // They agreed when they were added.
  hasAgreed: true,
});

export function EditCandidateSection({ candidateId }: { candidateId: string }) {
  const candidate = useCandidate(candidateId);
  const jobs = useOpenJobs();
  const readResume = useReadResume();
  const updateCandidate = useUpdateCandidate(candidateId);
  const [savedName, setSavedName] = useState<string | null>(null);
  const profileHref = `/candidates/${candidateId}`;

  return (
    <>
      <PageHeader
        backLink={{ href: profileHref, label: 'Back to the profile' }}
        title="Edit candidate details"
        description={candidate.data && `${candidate.data.name}. ${formatAdded(candidate.data)}.`}
      />
      {savedName !== null ? (
        <CandidateSavedPanel
          title={`Changes to ${savedName} are saved`}
          description="Your team sees the new details from now on."
          profileHref={profileHref}
          againLabel="Edit again"
          onAgain={() => setSavedName(null)}
        />
      ) : (
        <AsyncContent
          data={candidate.data && jobs.data && { candidate: candidate.data, jobs: jobs.data }}
          error={candidate.error ?? jobs.error}
          onRetry={() => void Promise.all([candidate.refetch(), jobs.refetch()])}
          loadingLabel="Loading the details…"
        >
          {(data) => (
            <CandidateForm
              isNew={false}
              defaultValues={toInput(data.candidate)}
              jobs={data.jobs}
              isReading={readResume.isPending}
              onReadResume={readResume.mutateAsync}
              onSubmit={async (values) => setSavedName((await updateCandidate.mutateAsync(values)).name)}
              cancelHref={profileHref}
            />
          )}
        </AsyncContent>
      )}
    </>
  );
}
