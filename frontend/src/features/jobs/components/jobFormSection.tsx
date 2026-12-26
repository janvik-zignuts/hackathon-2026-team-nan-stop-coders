'use client';

import { AsyncContent } from '@/components/asyncContent';
import { notify } from '@/lib/notify';

import { useCreateJob } from '../api/hooks/useCreateJob';
import { useJob } from '../api/hooks/useJob';
import { useUpdateJob } from '../api/hooks/useUpdateJob';
import type { JobInput, JobOutput } from '../schema';
import type { Job, JobStatus, JobUpdatePatch } from '../types';
import { JobForm } from './jobForm';

const NEW_JOB: JobInput = {
  title: '',
  description: '',
  industry: '',
  requirements: [],
  department: '',
  employment_type: '',
  experience_min: '',
  experience_max: '',
  openings: '1',
  status: 'active',
};

const toInput = (job: Job): JobInput => ({
  title: job.title,
  description: job.description,
  // A backend from before these two fields does not send them.
  industry: job.industry ?? '',
  requirements: job.requirements ?? [],
  department: job.department ?? '',
  employment_type: job.employment_type ?? '',
  experience_min: job.experience_min === null ? '' : String(job.experience_min),
  experience_max: job.experience_max === null ? '' : String(job.experience_max),
  openings: String(job.openings),
  status: job.status,
});

function toPatch(job: Job, values: JobOutput): JobUpdatePatch {
  // The API refuses the other details as soon as someone applied or was invited.
  if (!job.can_edit_details) return { title: values.title, status: values.status, openings: values.openings };
  // An empty value clears the detail only as `null`. As `undefined` it would not be sent at all.
  return {
    ...values,
    employment_type: values.employment_type ?? null,
    experience_min: values.experience_min ?? null,
    experience_max: values.experience_max ?? null,
  };
}

type JobFormSectionProps = {
  /** Null for a new opening. */
  jobId: string | null;
  /** Goes on to what comes after the details. Also called when nothing had to be saved. */
  onSaved: (job: { id: string; status: JobStatus }) => Promise<void>;
  /** Must be stable. */
  onDirtyChange: (isDirty: boolean) => void;
};

/** The details of an opening. Its skills, rounds and questions have steps of their own. */
export function JobFormSection({ jobId, ...props }: JobFormSectionProps) {
  return jobId ? <EditJobForm jobId={jobId} {...props} /> : <NewJobForm {...props} />;
}

function NewJobForm({ onSaved, onDirtyChange }: Omit<JobFormSectionProps, 'jobId'>) {
  const createJob = useCreateJob();
  const create = async (values: JobOutput) => {
    // The form only offers "Closed" while editing, so status here is always "draft" or "active".
    const job = await createJob.mutateAsync({ ...values, status: values.status as 'draft' | 'active' });
    notify.success('Opening created.');
    await onSaved(job);
  };
  return (
    <JobForm defaultValues={NEW_JOB} canEditDetails isEditing={false} onSubmit={create} onDirtyChange={onDirtyChange} />
  );
}

function EditJobForm({ jobId, onSaved, onDirtyChange }: JobFormSectionProps & { jobId: string }) {
  const job = useJob(jobId);
  const updateJob = useUpdateJob();

  const save = async (saved: Job, values: JobOutput, isDirty: boolean) => {
    if (isDirty) {
      await updateJob.mutateAsync({ id: saved.id, patch: toPatch(saved, values) });
      notify.success('Opening updated.');
    }
    await onSaved({ id: saved.id, status: values.status });
  };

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
          defaultValues={toInput(data)}
          canEditDetails={data.can_edit_details}
          isEditing
          onSubmit={(values, isDirty) => save(data, values, isDirty)}
          onDirtyChange={onDirtyChange}
        />
      )}
    </AsyncContent>
  );
}
