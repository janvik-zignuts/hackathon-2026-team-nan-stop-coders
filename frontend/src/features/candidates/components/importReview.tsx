'use client';

import { useId, useState } from 'react';

import { FilterPills } from '@/components/filterPills';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import { countCandidates, focusOnMount } from '../display';
import { getImportIssue } from '../importIssues';
import type { ImportFile, ImportRow, OpenJob } from '../types';
import { ImportTable, type CheckedRow } from './importTable';

type View = 'all' | 'ready' | 'not_ready';

type ImportReviewProps = {
  file: ImportFile;
  jobs: OpenJob[];
  isSaving: boolean;
  onCancel: () => void;
  onSave: (rows: ImportRow[], leftOutCount: number) => void;
};

/** Check, correct and choose the rows of a file before they are saved. */
export function ImportReview({ file, jobs, isSaving, onCancel, onSave }: ImportReviewProps) {
  const id = useId();
  const [rows, setRows] = useState(file.rows);
  const [excluded, setExcluded] = useState<ReadonlySet<number>>(new Set());
  const [openKey, setOpenKey] = useState<number | null>(null);
  const [view, setView] = useState<View>('all');
  const [hasAgreed, setHasAgreed] = useState(false);
  const [wasTried, setWasTried] = useState(false);

  const checked = rows.map((row): CheckedRow => {
    const issue = getImportIssue(row, rows, file.existingEmails, jobs);
    return {
      row,
      issue,
      title: row.name.trim() || `Row ${row.key + 2}`,
      isChosen: !issue && !excluded.has(row.key),
    };
  });
  const ready = checked.filter(({ issue }) => !issue);
  const chosen = ready.filter(({ isChosen }) => isChosen);
  const leftOut = checked.length - chosen.length;
  // An open row stays, so correcting it does not make it disappear while typing.
  const visible = checked.filter(
    ({ row, issue }) => view === 'all' || (view === 'ready') === !issue || row.key === openKey,
  );

  let problem = '';
  if (wasTried && !chosen.length) problem = 'Choose at least one ready candidate.';
  else if (wasTried && !hasAgreed) problem = 'Confirm that they agreed before you save.';

  const save = () => {
    setWasTried(true);
    if (chosen.length && hasAgreed)
      onSave(
        chosen.map(({ row }) => row),
        leftOut,
      );
  };

  return (
    <div ref={focusOnMount} tabIndex={-1} className="flex flex-col gap-6 outline-none">
      <PageHeader
        title="Check imported candidates"
        description={`${rows.length} ${rows.length === 1 ? 'row' : 'rows'} found in ${file.fileName}. Nothing is saved yet.`}
        actions={
          <Button type="button" variant="outline" disabled={isSaving} onClick={onCancel}>
            Cancel import
          </Button>
        }
      />
      <FilterPills
        label="Filter imported candidates"
        value={view}
        onValueChange={(next) => {
          setView(next);
          setOpenKey(null);
        }}
        options={[
          { value: 'all', label: `All ${checked.length}` },
          { value: 'ready', label: `Ready ${ready.length}` },
          { value: 'not_ready', label: `Not ready ${checked.length - ready.length}` },
        ]}
      />
      {visible.length ? (
        <ImportTable
          rows={visible}
          openKey={openKey}
          jobTitles={jobs.map(({ title }) => title)}
          areAllChosen={ready.length > 0 && chosen.length === ready.length}
          onChooseAll={(isChosen) => setExcluded(new Set(isChosen ? [] : ready.map(({ row }) => row.key)))}
          onChoose={(key, isChosen) => {
            const next = new Set(excluded);
            if (isChosen) next.delete(key);
            else next.add(key);
            setExcluded(next);
          }}
          onToggle={(key) => setOpenKey(openKey === key ? null : key)}
          onChange={(key, patch) => setRows(rows.map((row) => (row.key === key ? { ...row, ...patch } : row)))}
        />
      ) : (
        <p>Nothing here. Every row is in the other group.</p>
      )}
      <Panel tone="mint" aria-label="Save">
        <div className="space-y-1">
          <h2>{countCandidates(chosen.length)} chosen</h2>
          <p role="status">
            {leftOut
              ? `${leftOut} ${leftOut === 1 ? 'row is' : 'rows are'} left out. Fix or tick ${leftOut === 1 ? 'it' : 'them'} above to include ${leftOut === 1 ? 'it' : 'them'}.`
              : 'Every row is included.'}
          </p>
        </div>
        <label className="flex items-start gap-3 font-bold">
          <input
            type="checkbox"
            className="size-6 shrink-0 accent-primary"
            checked={hasAgreed}
            aria-describedby={`${id}-problem`}
            onChange={(event) => setHasAgreed(event.target.checked)}
          />
          These candidates agreed to share their details with us
        </label>
        <p id={`${id}-problem`} role="alert" className="text-destructive empty:hidden">
          {problem}
        </p>
        <Button type="button" className="self-start" disabled={isSaving} aria-busy={isSaving} onClick={save}>
          {chosen.length ? `Save ${countCandidates(chosen.length)}` : 'Save candidates'}
        </Button>
        <p className="text-sm">Saving is free and sends nothing. 1 credit is used only when an interview starts.</p>
      </Panel>
    </div>
  );
}
