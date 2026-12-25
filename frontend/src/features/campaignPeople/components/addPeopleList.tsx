'use client';

import { DownloadIcon } from 'lucide-react';
import { useState } from 'react';

import { FileDrop } from '@/components/fileDrop';
import { FilterPills } from '@/components/filterPills';
import { LineList } from '@/components/lineList';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { SelectField } from '@/components/selectField';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';

import { useAddPeople } from '../api/hooks/useAddPeople';
import { useCheckPeopleList } from '../api/hooks/useCheckPeopleList';
import { useReadPeopleFile } from '../api/hooks/useReadPeopleFile';
import { countPeople } from '../display';
import { downloadSample, type PeopleFile } from '../readPeopleFile';
import type { CampaignJobOption, CheckedUploadRow, UploadCheck, UploadResult } from '../types';
import { getOpenJobs, NoOpenPosition } from './noOpenPosition';

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const FILE_TYPES = /\.(csv|xlsx)$/i;

/** A refused position or row says more than the general message. */
const getErrorText = (error: Error) =>
  (error instanceof ApiError && Object.values(error.fieldErrors)[0]) || error.message;

type AddPeopleListProps = { campaignId: string; jobs: readonly CampaignJobOption[] };

/** Choose a position and a file, check everyone, then add the ones who are ready. */
export function AddPeopleList({ campaignId, jobs }: AddPeopleListProps) {
  const openJobs = getOpenJobs(jobs);
  const [jobId, setJobId] = useState(openJobs.length === 1 ? openJobs[0].id : '');
  const [file, setFile] = useState<PeopleFile | null>(null);
  const [typeError, setTypeError] = useState('');
  const readFile = useReadPeopleFile();
  const checkList = useCheckPeopleList(campaignId);
  const addPeople = useAddPeople(campaignId);

  if (!openJobs.length) return <NoOpenPosition />;
  if (addPeople.data) return <AddedPeople result={addPeople.data} />;

  const check = (rows: PeopleFile['rows']) => {
    addPeople.reset();
    checkList.mutate({ job_id: jobId, rows });
  };
  const position = openJobs.find(({ id }) => id === jobId)?.title ?? '';

  if (file) {
    const error = addPeople.error ?? checkList.error;
    // The list changed since the check, or the campaign stopped taking people. A new check tells which.
    const canCheckAgain = !!checkList.error || (addPeople.error instanceof ApiError && addPeople.error.status === 409);
    const ready = checkList.data?.ready ?? 0;
    return (
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="min-w-0 wrap-anywhere">
            <strong>{file.fileName}</strong>
            <span className="block text-muted-foreground">
              {countPeople(file.rows.length)} for {position}
            </span>
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={addPeople.isPending}
            onClick={() => {
              setFile(null);
              readFile.reset();
              checkList.reset();
              addPeople.reset();
            }}
          >
            Choose another file
          </Button>
        </div>

        {checkList.isPending && <p role="status">Checking {countPeople(file.rows.length)}…</p>}
        {checkList.data && <CheckedList check={checkList.data} />}
        {error && (
          <div role="alert" className="flex flex-col items-start gap-3 rounded-lg bg-danger p-4 text-danger-foreground">
            <p className="font-bold">{getErrorText(error)}</p>
            {canCheckAgain && (
              <Button type="button" variant="outline" className="text-foreground" onClick={() => check(file.rows)}>
                Check the list again
              </Button>
            )}
          </div>
        )}
        {ready > 0 && <p>Each person gets an email with their personal link as soon as you add them.</p>}

        <ModalFooter isBusy={addPeople.isPending}>
          <ModalCancel />
          <Button
            type="button"
            disabled={!ready || addPeople.isPending}
            aria-busy={addPeople.isPending}
            onClick={() => addPeople.mutate({ job_id: jobId, rows: file.rows })}
          >
            {addPeople.isPending ? 'Adding…' : ready ? `Add ${countPeople(ready)}` : 'Add people'}
          </Button>
        </ModalFooter>
      </div>
    );
  }

  const read = (chosen: File) => {
    if (!FILE_TYPES.test(chosen.name) || chosen.size > MAX_FILE_BYTES) {
      setTypeError('Choose a CSV or XLSX file of up to 10 MB.');
      return;
    }
    setTypeError('');
    readFile.mutate(chosen, {
      onSuccess: (people) => {
        setFile(people);
        check(people.rows);
      },
    });
  };
  const problem = typeError || readFile.error?.message;

  return (
    <div className="flex flex-col gap-4">
      <SelectField
        label="Position"
        placeholder="Choose one"
        description="Everyone in the file is added for this position."
        options={openJobs.map(({ id, title }) => ({ value: id, label: title }))}
        value={jobId || null}
        onValueChange={(id) => setJobId(id ?? '')}
        disabled={readFile.isPending}
        required
      />
      <FileDrop
        title={readFile.isPending ? readFile.variables.name : 'Upload a CSV or Excel file'}
        description={
          readFile.isPending
            ? 'Reading the file…'
            : jobId
              ? 'CSV or XLSX, up to 1,000 people. Only the first sheet is read.'
              : 'Choose the position first.'
        }
        accept=".csv,.xlsx"
        buttonLabel="Choose file"
        isBusy={!jobId || readFile.isPending}
        onFile={read}
      />
      {problem && (
        <p role="alert" className="text-destructive">
          {problem}
        </p>
      )}
      <div className="flex flex-col gap-2">
        <h3>New to this? Start with the sample file</h3>
        <p>
          <strong>Needed columns:</strong> name and email. <strong>Optional:</strong> phone, degree, graduation year,
          marks, experience, location, source. Write marks as a plain number, such as 78.5.
        </p>
        <Button type="button" variant="outline" className="self-start" onClick={downloadSample}>
          <DownloadIcon aria-hidden />
          Download sample file
        </Button>
      </div>
    </div>
  );
}

type View = 'all' | CheckedUploadRow['status'];

function CheckedList({ check }: { check: UploadCheck }) {
  const [view, setView] = useState<View>('all');
  const shown = check.rows.filter(({ status }) => view === 'all' || status === view);
  return (
    <>
      <FilterPills<View>
        label="Filter the list"
        value={view}
        onValueChange={setView}
        options={[
          { value: 'all', label: `All ${check.rows.length}` },
          { value: 'ready', label: `Ready ${check.ready}` },
          { value: 'problem', label: `Not ready ${check.with_problems}` },
        ]}
      />
      {check.with_problems > 0 && (
        <p>
          {check.ready > 0
            ? 'People who are not ready are left out. To include them, correct the file and choose it again.'
            : 'Nobody can be added yet. Correct the file and choose it again.'}
        </p>
      )}
      {shown.length ? <RowList rows={shown} label="People in the file" /> : <p>Nobody is in this group.</p>}
    </>
  );
}

function RowList({ rows, label }: { rows: readonly CheckedUploadRow[]; label: string }) {
  return (
    <LineList aria-label={label}>
      {rows.map(({ row, name, email, status, problems }) => (
        <li key={row} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
          <div className="min-w-0 flex-1 basis-52 wrap-anywhere">
            <strong>{name || `Row ${row}`}</strong>
            <span className="block text-sm text-muted-foreground">
              Row {row}
              {email && `, ${email}`}
            </span>
            {problems.length > 0 && <span className="block">{problems.join('. ')}.</span>}
          </div>
          <Badge variant={status === 'ready' ? 'success' : 'warning'}>
            {status === 'ready' ? 'Ready' : 'Not ready'}
          </Badge>
        </li>
      ))}
    </LineList>
  );
}

function AddedPeople({ result: { added, skipped, skipped_rows } }: { result: UploadResult }) {
  return (
    <div className="flex flex-col gap-4">
      <p role="status">
        <strong>{added ? `${countPeople(added)} ${added === 1 ? 'is' : 'are'} added.` : 'Nobody was added.'}</strong>
        {added > 0 && ' Emails with personal links are on their way.'}
        {skipped > 0 && ` ${countPeople(skipped)} left out:`}
      </p>
      {skipped_rows.length > 0 && <RowList rows={skipped_rows} label="People who were left out" />}
      <ModalFooter>
        <ModalCancel>Close</ModalCancel>
      </ModalFooter>
    </div>
  );
}
