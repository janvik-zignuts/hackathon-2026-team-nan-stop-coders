'use client';

import { useRouter } from 'next/navigation';
import { useId, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { FileDrop } from '@/components/fileDrop';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { SelectBox } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { Field, FieldError, FieldLabel } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';

import { useCreateCandidate } from '../api/hooks/useCreateCandidate';
import { useCreateCandidates } from '../api/hooks/useCreateCandidates';
import { useJobSkills } from '../api/hooks/useJobSkills';
import { useOpenJobs } from '../api/hooks/useOpenJobs';
import { useReadings } from '../api/hooks/useReadings';
import { countCandidates, focusOnMount } from '../display';
import { resumeDraftSchema, toBulkItem, toCreateInput, toResumeDraft, type CandidateInput } from '../schema';
import type { JobOption, Reading } from '../types';
import { READING_LABELS } from '../resumeFile';
import { MAX_RESUMES, useResumeUploads, type ResumeUpload } from '../useResumeUploads';
import { ReadingPanel } from './readingPanel';
import { ResumeDraftForm } from './resumeDraftForm';
import { ResumeList, type ResumeListItem } from './resumeList';
import { ResumePreview } from './resumePreview';

const UNREAD_NOTES: Partial<Record<Reading['status'], string>> = {
  unreadable: 'This file has no text that AI can read. Type the details.',
  failed: 'AI could not read this file. Type the details.',
};

/** The first thing to correct, or an empty string when the candidate can be saved. */
function getProblem(draft: CandidateInput): string {
  const issues = resumeDraftSchema.safeParse(draft).error?.issues ?? [];
  if (!issues.length) return '';
  return issues.length === 1 ? issues[0].message : `${issues[0].message} And ${issues.length - 1} more.`;
}

const without = <T,>(record: Readonly<Record<number, T>>, key: number): Record<number, T> =>
  Object.fromEntries(Object.entries(record).filter(([name]) => name !== String(key)));

export function ResumeBatchSection() {
  const jobs = useOpenJobs();
  return (
    <AsyncContent
      data={jobs.data}
      error={jobs.error}
      onRetry={() => void jobs.refetch()}
      loadingLabel="Loading the positions…"
    >
      {(openJobs) => <ResumeBatch jobs={openJobs} />}
    </AsyncContent>
  );
}

/** Several resumes for one position: AI reads each one, a person checks it, and they are saved together. */
function ResumeBatch({ jobs }: { jobs: JobOption[] }) {
  const id = useId();
  const router = useRouter();
  const { uploads, add, remove } = useResumeUploads();
  const createCandidate = useCreateCandidate();
  const createCandidates = useCreateCandidates();

  const [chosenJobId, setJobId] = useState('');
  const [hasAgreed, setHasAgreed] = useState(false);
  const [openKey, setOpenKey] = useState<number | null>(null);
  /** Only the resumes that a person changed. The others show what the AI read. */
  const [drafts, setDrafts] = useState<Readonly<Record<number, CandidateInput>>>({});
  /** Application IDs of the saved ones. */
  const [saved, setSaved] = useState<Readonly<Record<number, string>>>({});
  /** Why the API did not add someone. */
  const [refusals, setRefusals] = useState<Readonly<Record<number, string>>>({});
  const [message, setMessage] = useState('');
  const [wasTried, setWasTried] = useState(false);

  // A position that closed in the meantime is no longer in the list, so another one has to be chosen.
  const jobId = jobs.some((job) => job.id === chosenJobId) ? chosenJobId : '';
  const neededSkills = useJobSkills(jobId).data?.skills ?? [];
  const readings = useReadings(uploads.flatMap(({ readingId }) => readingId || []));
  const readingOf = ({ readingId }: ResumeUpload) => readings.data?.find((item) => item.reading_id === readingId);

  const rows = uploads.map((upload) => {
    const reading = readingOf(upload);
    const isRead = !!reading && reading.status !== 'waiting';
    const draft = drafts[upload.key] ?? (isRead ? toResumeDraft(reading) : undefined);
    return { ...upload, reading, draft, problem: draft ? getProblem(draft) : '' };
  });
  const unsaved = rows.filter(({ key }) => !(key in saved));
  const ready = unsaved.flatMap(({ key, draft, problem }) =>
    draft && !problem && !refusals[key] ? [{ key, draft }] : [],
  );
  const open = unsaved.find(({ key }) => key === openKey);

  const items = rows.map((row): ResumeListItem => {
    const { key, filename, readingId, error, reading, draft, problem } = row;
    const base = { key, filename, title: draft?.name.trim() || filename, applicationId: saved[key] ?? '' };
    if (key in saved) return { ...base, status: 'saved', note: '' };
    if (error) return { ...base, status: 'refused', note: error };
    if (!readingId) return { ...base, status: 'uploading', note: '' };
    if (!draft) return { ...base, status: 'reading', note: '' };
    const sample = reading?.is_simulated ? 'This is a sample result, not the real resume.' : '';
    if (refusals[key]) return { ...base, status: 'not_added', note: refusals[key] };
    if (problem) return { ...base, status: 'incomplete', note: UNREAD_NOTES[reading?.status ?? 'ready'] ?? problem };
    return { ...base, status: 'ready', note: sample };
  });

  // When the status cannot be loaded, only the uploads still move.
  const isStalled = !!readings.error;
  const waitingCount = items.filter(({ status }) => status === 'uploading' || status === 'reading').length;
  const isReading = items.some(({ status }) => status === 'uploading' || (status === 'reading' && !isStalled));

  /** One position and one consent count for every resume. */
  let blockedReason = '';
  if (!jobId) blockedReason = 'Choose a position first.';
  else if (!hasAgreed) blockedReason = 'Confirm that they agreed before you save.';
  const isSaving = createCandidate.isPending || createCandidates.isPending;

  const markSaved = (added: Record<number, string>) => {
    setSaved({ ...saved, ...added });
    if (openKey !== null && openKey in added) setOpenKey(null);
    // Nothing is left to do here.
    if (unsaved.every(({ key }) => key in added)) router.push('/candidates');
  };

  const saveOne = async (key: number, values: CandidateInput) => {
    setMessage('');
    const { application_id } = await createCandidate.mutateAsync(toCreateInput({ ...values, job_id: jobId }));
    markSaved({ [key]: application_id });
  };

  const saveAll = () => {
    setWasTried(true);
    setMessage('');
    if (blockedReason || !ready.length) return;
    createCandidates.mutate(
      { job_id: jobId, items: ready.map(({ draft }) => toBulkItem(draft)) },
      {
        onSuccess: (result) => {
          const added: Record<number, string> = {};
          const refused: Record<number, string> = {};
          for (const { index, application_id, problem } of result.items) {
            const { key } = ready[index];
            if (application_id) added[key] = application_id;
            else refused[key] = problem;
          }
          setRefusals({ ...refusals, ...refused });
          const addedText = result.added
            ? `${countCandidates(result.added)} ${result.added === 1 ? 'is' : 'are'} added. `
            : '';
          const skippedText = result.skipped
            ? `${countCandidates(result.skipped)} could not be added. The reason is next to each resume.`
            : '';
          setMessage(addedText + skippedText);
          markSaved(added);
        },
        onError: (error) => {
          // One wrong resume makes the API refuse all of them: "items.2.email".
          const fieldErrors = error instanceof ApiError ? error.fieldErrors : {};
          const refused: Record<number, string> = {};
          for (const [name, text] of Object.entries(fieldErrors)) {
            const row = ready[Number(/^items\.(\d+)/.exec(name)?.[1] ?? NaN)];
            if (row) refused[row.key] = text;
          }
          setRefusals({ ...refusals, ...refused });
          setMessage(
            fieldErrors.job_id ??
              (Object.keys(refused).length
                ? 'Nobody is added yet. Correct the marked resumes, then save again.'
                : error.message),
          );
        },
      },
    );
  };

  let batchProblem = '';
  if (wasTried && blockedReason) batchProblem = blockedReason;
  else if (wasTried && unsaved.length > 0 && !ready.length) batchProblem = 'No resume is ready to save yet.';

  return (
    <div className="flex flex-col gap-6">
      <Panel aria-label="Position and resumes">
        <Field className="max-w-105" data-invalid={wasTried && !jobId}>
          <FieldLabel htmlFor={`${id}-job`}>Position they are applying for</FieldLabel>
          <SelectBox
            id={`${id}-job`}
            options={jobs.map(({ id: value, title }) => ({ value, label: title }))}
            value={jobId}
            onValueChange={setJobId}
            disabled={isSaving}
            aria-invalid={wasTried && !jobId}
            aria-describedby={`${id}-job-error`}
          />
          <FieldError
            id={`${id}-job-error`}
            errors={[
              !jobs.length
                ? { message: 'No position is open yet. Create one first.' }
                : wasTried && !jobId
                  ? { message: 'Choose a position.' }
                  : undefined,
            ]}
          />
        </Field>
        <FileDrop
          title={
            isReading
              ? `AI is reading ${waitingCount === 1 ? '1 resume' : `${waitingCount} resumes`}`
              : 'Upload the resumes'
          }
          description={
            isReading
              ? 'Each one is ready to check as soon as AI has read it. You can add more meanwhile.'
              : `PDF or DOCX, up to 10 MB each and ${MAX_RESUMES} at a time.`
          }
          isReading={isReading}
          lookingFor={READING_LABELS}
          accept=".pdf,.docx"
          buttonLabel={rows.length ? 'Add more files' : 'Choose files'}
          isBusy={isSaving || uploads.length >= MAX_RESUMES}
          onFiles={(files) => {
            const tooMany = add(files);
            setMessage(
              tooMany
                ? `Only ${MAX_RESUMES} resumes fit at a time, so ${tooMany} ${tooMany === 1 ? 'file was' : 'files were'} left out.`
                : '',
            );
          }}
        />
      </Panel>

      {rows.length > 0 && (
        <section aria-labelledby={`${id}-list`} className="flex flex-col gap-4">
          <h2 id={`${id}-list`}>Resumes</h2>
          <p role="status" className="text-muted-foreground">
            {ready.length} of {rows.length} ready to save.
          </p>
          {isReading && (
            <ProgressBar value={((rows.length - waitingCount) / rows.length) * 100} label="Resumes that AI has read" />
          )}
          {readings.error && (
            <div role="alert" className="flex flex-wrap items-center gap-3 text-destructive">
              <p>{readings.error.message}</p>
              <Button type="button" variant="outline" size="sm" onClick={() => void readings.refetch()}>
                Try again
              </Button>
            </div>
          )}
          <ResumeList
            items={items}
            openKey={openKey}
            isLocked={isSaving}
            isStalled={isStalled}
            onOpen={setOpenKey}
            onRemove={(key) => {
              remove(key);
              setDrafts(without(drafts, key));
              setRefusals(without(refusals, key));
              if (key === openKey) setOpenKey(null);
            }}
          />
        </section>
      )}

      {open && (
        <section
          key={open.key}
          ref={focusOnMount}
          tabIndex={-1}
          aria-label={`Details of ${open.filename}`}
          className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 outline-none lg:grid-cols-2 lg:gap-8"
        >
          <div className="flex min-w-0 flex-col gap-4 lg:sticky lg:top-24">
            <h2 className="wrap-anywhere">{open.filename}</h2>
            <ResumePreview readingId={open.readingId} filename={open.filename} isWaiting={!open.draft} />
          </div>
          {open.draft ? (
            <ResumeDraftForm
              defaultValues={open.draft}
              neededSkills={neededSkills}
              isLocked={isSaving}
              blockedReason={blockedReason}
              onChange={(values) => {
                setDrafts((current) => ({ ...current, [open.key]: values }));
                setRefusals((current) => (open.key in current ? without(current, open.key) : current));
              }}
              onSave={(values) => saveOne(open.key, values)}
            />
          ) : (
            <ReadingPanel />
          )}
        </section>
      )}

      {rows.length > 0 && (
        <Panel tone="mint" aria-label="Save">
          <h2>{ready.length ? `${countCandidates(ready.length)} ready` : 'Check the resumes'}</h2>
          <p>Resumes that are still being read, or need details, are left out until they are ready.</p>
          <label className="flex items-start gap-3 font-bold">
            <input
              type="checkbox"
              className="size-6 shrink-0 accent-primary"
              checked={hasAgreed}
              disabled={isSaving}
              aria-describedby={`${id}-problem`}
              onChange={(event) => setHasAgreed(event.target.checked)}
            />
            These candidates agreed to share their details with us
          </label>
          <p id={`${id}-problem`} role="alert" className="text-destructive empty:hidden">
            {batchProblem}
          </p>
          <Button type="button" className="self-start" disabled={isSaving} aria-busy={isSaving} onClick={saveAll}>
            {createCandidates.isPending
              ? 'Saving…'
              : ready.length
                ? `Save ${countCandidates(ready.length)}`
                : 'Save candidates'}
          </Button>
          <p role="status" className="empty:hidden">
            {message}
          </p>
          <p className="text-sm">Saving is free and sends nothing. 1 credit is used only when an interview starts.</p>
        </Panel>
      )}
    </div>
  );
}
