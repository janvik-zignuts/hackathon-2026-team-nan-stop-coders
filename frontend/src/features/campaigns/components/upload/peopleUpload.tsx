'use client';

import { DownloadIcon } from 'lucide-react';
import { useId, useState } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { FileDrop } from '@/components/fileDrop';
import { Panel } from '@/components/panel';
import { SelectField } from '@/components/selectField';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { downloadCsv } from '@/lib/downloadText';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';

import { useCheckUpload } from '../../api/hooks/useCheckUpload';
import { useConfirmUpload } from '../../api/hooks/useConfirmUpload';
import { errorText } from '../../display';
import { EXAMPLE_CSV, readImportRows } from '../../importRows';
import type { AddResult, Campaign, ImportRow, UploadCheck, UploadRow } from '../../types';

const MAX_FILE_BYTES = 5 * 1024 * 1024;
const people = (count: number) => plural(count, 'person', 'people');

const COLUMNS: DataTableColumn<UploadRow>[] = [
  { id: 'row', header: 'Line', cell: ({ row }) => row },
  { id: 'name', header: 'Name', isRowHeader: true, cell: ({ name }) => name || 'No name' },
  { id: 'email', header: 'Email', cell: ({ email }) => email || 'No email' },
  {
    id: 'status',
    header: 'Check',
    cell: ({ status, problems }) =>
      status === 'ready' ? (
        <Badge variant="success">Ready</Badge>
      ) : (
        <span className="whitespace-normal">{problems.join(' ')}</span>
      ),
  },
];

type Checked = { rows: ImportRow[]; result: UploadCheck };

/** Read, check, then add. The check adds nobody. */
export function PeopleUpload({ campaign }: { campaign: Campaign }) {
  const id = useId();
  const jobs = campaign.jobs.filter((job) => job.status === 'active');
  const [jobId, setJobId] = useState<string | null>(jobs.length === 1 ? jobs[0].job_id : null);
  const [text, setText] = useState('');
  const [problem, setProblem] = useState('');
  const [checked, setChecked] = useState<Checked | null>(null);
  const [added, setAdded] = useState<AddResult | null>(null);
  const check = useCheckUpload(campaign.id);
  const confirm = useConfirmUpload(campaign.id);
  const isBusy = check.isPending || confirm.isPending;

  const readFile = async (file: File) => {
    if (!/\.(csv|tsv|txt)$/i.test(file.name)) {
      return setProblem('Use a CSV file. In Excel or Google Sheets, choose "Save as" or "Download", then CSV.');
    }
    if (file.size > MAX_FILE_BYTES) return setProblem('This file is larger than 5 MB.');
    const content = await file.text();
    setText(content);
    runCheck(content);
  };

  const runCheck = (content: string) => {
    setAdded(null);
    setChecked(null);
    if (!jobId) return setProblem('Choose a job first.');
    const { rows, problem: found } = readImportRows(content);
    setProblem(found ?? '');
    if (!rows) return;
    check.mutate(
      { jobId, rows },
      {
        onSuccess: (result) => setChecked({ rows, result }),
        onError: (error) => setProblem(errorText(error)),
      },
    );
  };

  const add = ({ rows }: Checked) =>
    jobId &&
    confirm.mutate(
      { jobId, rows },
      {
        onSuccess: (result) => {
          notify.success(`${people(result.added)} added.`);
          setAdded(result);
          setChecked(null);
          setText('');
        },
        onError: (error) => setProblem(errorText(error)),
      },
    );

  return (
    <Panel aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>1. The list of people</h2>
      <p>Each new person gets an email with their personal link. We check the list before anybody is added.</p>
      <SelectField
        label="Job"
        containerClassName="max-w-md"
        value={jobId}
        disabled={isBusy}
        onValueChange={(next) => {
          setJobId(next);
          // The rules and the people who already applied are different for another job.
          setChecked(null);
          setProblem('');
        }}
        options={jobs.map((job) => ({ value: job.job_id, label: job.title }))}
        required
      />
      <FileDrop
        title="Add a CSV file"
        description="Up to 1,000 people. The first line names the columns."
        accept=".csv,.tsv,.txt"
        buttonLabel="Choose a file"
        isBusy={isBusy}
        onFile={(file) => void readFile(file)}
        actions={
          <Button type="button" variant="ghost" onClick={() => downloadCsv('people-example.csv', EXAMPLE_CSV)}>
            <DownloadIcon aria-hidden />
            Example file
          </Button>
        }
      />
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-text`}>Or paste rows from a spreadsheet</Label>
        <Textarea
          id={`${id}-text`}
          rows={5}
          spellCheck={false}
          className="max-h-80 font-mono text-sm"
          placeholder={EXAMPLE_CSV}
          disabled={isBusy}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            setChecked(null);
            setProblem('');
          }}
        />
      </div>
      {problem && (
        <p role="alert" className="rounded-lg bg-danger p-3 text-danger-foreground">
          {problem}
        </p>
      )}
      {!checked && (
        <Button
          type="button"
          className="self-start max-sm:w-full"
          disabled={isBusy || !text.trim()}
          onClick={() => runCheck(text)}
        >
          {check.isPending ? 'Checking…' : 'Check the list'}
        </Button>
      )}

      {checked && (
        <div className="flex flex-col gap-4 border-t pt-4">
          <p role="status">
            <strong>{people(checked.result.ready)} ready.</strong>{' '}
            {checked.result.with_problems > 0 &&
              `${people(checked.result.with_problems)} with a problem. They are skipped.`}
          </p>
          <DataTable
            caption="Checked people"
            columns={COLUMNS}
            // The ones to look at come first.
            data={checked.result.rows.toSorted((a, b) => Number(a.status === 'ready') - Number(b.status === 'ready'))}
            getRowId={({ row }) => String(row)}
            emptyState={null}
          />
          <div className="flex flex-wrap gap-3">
            <Button
              type="button"
              className="max-sm:w-full"
              disabled={isBusy || !checked.result.ready}
              onClick={() => add(checked)}
            >
              {confirm.isPending ? 'Adding…' : `Add ${people(checked.result.ready)}`}
            </Button>
            <Button
              type="button"
              variant="outline"
              className="max-sm:w-full"
              disabled={isBusy}
              onClick={() => setChecked(null)}
            >
              Change the list
            </Button>
          </div>
        </div>
      )}

      {added && (
        <div role="status" className="flex flex-col gap-3 border-t pt-4">
          <p>
            <strong>{people(added.added)} added.</strong> {added.skipped > 0 && `${people(added.skipped)} skipped.`}
          </p>
          {added.skipped_rows.length > 0 && (
            <DataTable
              caption="Skipped people"
              columns={COLUMNS}
              data={added.skipped_rows}
              getRowId={({ row }) => String(row)}
              emptyState={null}
            />
          )}
        </div>
      )}
    </Panel>
  );
}
