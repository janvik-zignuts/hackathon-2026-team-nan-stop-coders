'use client';

import { useRouter } from 'next/navigation';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { Note } from '@/components/note';
import { PageHeader } from '@/components/pageHeader';

import { useCandidate } from '../api/hooks/useCandidate';
import { useOpenJobs } from '../api/hooks/useOpenJobs';
import { useUpdateCandidate } from '../api/hooks/useUpdateCandidate';
import { formatAdded } from '../display';
import { toCandidateInput, toUpdateInput, type CandidateInput } from '../schema';
import type { CandidateProfile, JobOption } from '../types';
import { CandidateForm } from './candidateForm';

/** The candidate's own job stays in the list after it closes. */
const withOwnJob = (jobs: JobOption[], { job }: CandidateProfile): JobOption[] =>
  !job || jobs.some(({ id }) => id === job.id) ? jobs : [{ id: job.id, title: job.name }, ...jobs];

export function EditCandidateSection({ candidateId }: { candidateId: string }) {
  const router = useRouter();
  const candidate = useCandidate(candidateId);
  const jobs = useOpenJobs();
  const updateCandidate = useUpdateCandidate(candidateId);
  const profileHref = `/candidates/${candidateId}`;

  const save = async (values: CandidateInput, initialValues: CandidateInput) => {
    const patch = toUpdateInput(values, initialValues);
    if (!Object.keys(patch).length) {
      toast.info('Nothing has changed yet.');
      return;
    }
    await updateCandidate.mutateAsync(patch);
    router.push(profileHref);
  };

  return (
    <>
      <PageHeader
        backLink={{ href: profileHref, label: 'Back to the profile' }}
        title="Edit candidate details"
        description={candidate.data && `${candidate.data.name}. ${formatAdded(candidate.data)}.`}
      />
      <AsyncContent
        data={candidate.data && jobs.data && { candidate: candidate.data, jobs: jobs.data }}
        error={candidate.error ?? jobs.error}
        onRetry={() => void Promise.all([candidate.refetch(), jobs.refetch()])}
        loadingLabel="Loading the details…"
      >
        {(data) =>
          data.candidate.type === 'CAMPAIGN' ? (
            <Note>This person applied through a campaign, so their details cannot be edited here.</Note>
          ) : (
            <CandidateForm
              isNew={false}
              defaultValues={toCandidateInput(data.candidate)}
              jobs={withOwnJob(data.jobs, data.candidate)}
              canChangeJob={data.candidate.can_change_job}
              onSubmit={save}
              cancelHref={profileHref}
            />
          )
        }
      </AsyncContent>
    </>
  );
}
