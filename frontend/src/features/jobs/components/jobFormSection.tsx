'use client';

import { useRouter } from 'next/navigation';
import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { notify } from '@/lib/notify';

import { useCreateJob } from '../api/hooks/useCreateJob';
import { useJob } from '../api/hooks/useJob';
import { useUpdateJob } from '../api/hooks/useUpdateJob';
import type { JobInput, JobOutput } from '../schema';
import { jobFormSearchParams } from '../searchParams';
import type { Job } from '../types';
import { JobForm } from './jobForm';

function getDefaultValues(job: Job | undefined): JobInput {
  if (!job) {
    return {
      title: '',
      description: '',
      department: '',
      employment_type: '',
      experience_min: '',
      experience_max: '',
      openings: '1',
      status: 'active',
      skills: [],
    };
  }
  return {
    title: job.title,
    description: job.description,
    department: job.department ?? '',
    employment_type: job.employment_type ?? '',
    experience_min: job.experience_min === null ? '' : String(job.experience_min),
    experience_max: job.experience_max === null ? '' : String(job.experience_max),
    openings: String(job.openings),
    status: job.status,
    skills: job.skills.map(({ name, need }) => ({ name, need })),
  };
}

/** A new opening, or changes to an existing one depending on whether `can_edit_details` allows them. */
function toPatch(job: Job, values: JobOutput) {
  if (job.can_edit_details) {
    // An empty value clears the detail only as `null`. As `undefined` it would not be sent at all.
    return {
      ...values,
      employment_type: values.employment_type ?? null,
      experience_min: values.experience_min ?? null,
      experience_max: values.experience_max ?? null,
    };
  }
  // Status, openings and skills can always change; the rest is locked while a campaign uses this job.
  return { status: values.status, openings: values.openings, skills: values.skills };
}

export function JobFormSection() {
  const router = useRouter();
  const [{ id: jobId }] = useQueryStates(jobFormSearchParams);
  const createJob = useCreateJob();
  const updateJob = useUpdateJob();

  const save = async (job: Job | undefined, values: JobOutput) => {
    if (job) {
      await updateJob.mutateAsync({ id: job.id, patch: toPatch(job, values) });
      notify.success('Opening updated.');
    } else {
      // The form only offers "Closed" while editing, so status here is always "draft" or "active".
      await createJob.mutateAsync({ ...values, status: values.status as 'draft' | 'active' });
      notify.success('Opening created.');
    }
    // The list shows active openings by default, so open it on the status that includes the saved one.
    router.push(`/openings?status=${values.status}`);
  };

  if (!jobId) {
    return (
      <JobForm
        defaultValues={getDefaultValues(undefined)}
        canEditDetails
        isEditing={false}
        onSubmit={(values) => save(undefined, values)}
      />
    );
  }

  return <EditJobForm jobId={jobId} onSave={save} />;
}

function EditJobForm({ jobId, onSave }: { jobId: string; onSave: (job: Job, values: JobOutput) => Promise<void> }) {
  const job = useJob(jobId);

  return (
    <AsyncContent
      data={job.data}
      error={job.error}
      onRetry={() => void job.refetch()}
      loadingLabel="Loading the opening…"
    >
      {(data) => (
        <JobForm
          key={data.id}
          defaultValues={getDefaultValues(data)}
          canEditDetails={data.can_edit_details}
          isEditing
          onSubmit={(values) => onSave(data, values)}
        />
      )}
    </AsyncContent>
  );
}
