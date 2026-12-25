'use client';

import { useRouter } from 'next/navigation';
import { useQueryStates } from 'nuqs';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';

import { useJob } from '../api/hooks/useJob';
import { useJobFields } from '../api/hooks/useJobFields';
import { useReadJobDescription } from '../api/hooks/useReadJobDescription';
import { useSaveJob } from '../api/hooks/useSaveJob';
import { jobDraftSchema, type JobInput } from '../schema';
import { jobFormSearchParams } from '../searchParams';
import type { Job, JobField } from '../types';
import { JobForm } from './jobForm';

function getDefaultValues(fields: JobField[], draft: Job | undefined): JobInput {
  const saved = jobDraftSchema.safeParse(draft);
  if (saved.success) return saved.data;
  return {
    title: '',
    field: 'it',
    experience: '2 to 4 years',
    descriptionFile: null,
    descriptionText: '',
    skills: fields.find(({ code }) => code === 'it')?.skills ?? [],
  };
}

export function JobFormSection() {
  const router = useRouter();
  const [{ draft: draftId }] = useQueryStates(jobFormSearchParams);
  const fields = useJobFields();
  const draft = useJob(draftId);
  const readDescription = useReadJobDescription();
  const saveJob = useSaveJob();

  const isReady = fields.data && (!draftId || draft.data);

  return (
    <AsyncContent
      data={isReady ? { fields: fields.data, draft: draft.data } : undefined}
      error={fields.error ?? draft.error}
      onRetry={() => void Promise.all([fields.refetch(), draftId && draft.refetch()])}
      loadingLabel="Loading the form…"
    >
      {(data) => (
        <JobForm
          fields={data.fields}
          defaultValues={getDefaultValues(data.fields, data.draft)}
          file={{ isReading: readDescription.isPending, pages: readDescription.data?.pages }}
          onReadFile={readDescription.mutateAsync}
          onSubmit={async (input, status) => {
            await saveJob.mutateAsync({ input, status, id: draftId ?? undefined });
            toast.success(status === 'draft' ? 'Saved as a draft.' : 'Position saved. Now set up its interview.');
            router.push(status === 'draft' ? '/positions' : '/templates');
          }}
        />
      )}
    </AsyncContent>
  );
}
