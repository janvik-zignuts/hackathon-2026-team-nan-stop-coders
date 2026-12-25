'use client';

import { AsyncContent } from '@/components/asyncContent';

import { useJobFields } from '../api/hooks/useJobFields';
import { useJobs } from '../api/hooks/useJobs';
import { useJobFilters } from '../useJobFilters';
import { JobListView } from './jobListView';

export function JobListSection() {
  const jobs = useJobs();
  const fields = useJobFields();
  const { filters, setField } = useJobFilters();

  return (
    <AsyncContent
      data={jobs.data && fields.data && { jobs: jobs.data, fields: fields.data }}
      error={jobs.error ?? fields.error}
      onRetry={() => void Promise.all([jobs.refetch(), fields.refetch()])}
      loadingLabel="Loading positions…"
    >
      {(data) => <JobListView {...data} field={filters.field} onFieldChange={(field) => void setField(field)} />}
    </AsyncContent>
  );
}
