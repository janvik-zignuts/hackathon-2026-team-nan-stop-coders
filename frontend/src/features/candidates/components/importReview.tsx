'use client';

import { useId, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { FilterPills } from '@/components/filterPills';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import { useImportCheck } from '../api/hooks/useImportCheck';
import { countCandidates, focusOnMount } from '../display';
import type { ImportFile, ImportRow, JobOption } from '../types';
import { ImportTable, type CheckedRow } from './importTable';

type View = 'all' | 'ready' | 'not_ready';

type ImportReviewProps = {
  file: ImportFile;
  jobs: JobOption[];
  isSaving: boolean;
  onCancel: () => void;
  onSave: (rows: ImportRow[]) => void;
};

/** Check, correct and choose the rows of a file before they are saved. */
export function ImportReview({ file, jobs, isSaving, onCancel, onSave }: ImportReviewProps) {
  const id = useId();
  const [rows, setRows] = useState(file.rows);
  // Changes apply while typing, but the server checks them only once the row is closed.
  const [rowsToCheck, setRowsToCheck] = useState(file.rows);
  const check = useImportCheck(rowsToCheck);
  const [excluded, setExcluded] = useState<ReadonlySet<number>>(new Set());
  const [openKey, setOpenKey] = useState<number | null>(null);
  const [view, setView] = useState<View>('all');
  const [hasAgreed, setHasAgreed] = useState(false);
  const [wasTried, setWasTried] = useState(false);

  const isUpToDate = rows === rowsToCheck && check.isSuccess && !check.isPlaceholderData;
  const checked = rows.map((row, index): CheckedRow => {
    const problems = row === rowsToCheck[index] ? (check.data?.[index]?.problems ?? null) : null;
    return {
      row,
      problems,
      title: row.name.trim() || `Row ${row.key + 2}`,
      isChosen: problems?.length === 0 && !excluded.has(row.key),
    };
  });
  const ready = checked.filter(({ problems }) => problems?.length === 0);
  const chosen = ready.filter(({ isChosen }) => isChosen);
  const leftOut = checked.length - chosen.length;
  // An open row stays, so correcting it does not make it disappear while typing.
  const visible = checked.filter(
    ({ row, problems }) => view === 'all' || (view === 'ready') === (problems?.length === 0) || row.key === openKey,
  );

  let problem = '';
  if (check.isError) problem = 'The last changes could not be checked. Try again.';
  else if (wasTried && !isUpToDate) problem = 'Your last changes are being checked. Save again in a moment.';
  else if (wasTried && !chosen.length) problem = 'Choose at least one ready candidate.';
  else if (wasTried && !hasAgreed) problem = 'Confirm that they agreed before you save.';

  const openRow = (key: number | null) => {
    setOpenKey(key);
    setRowsToCheck(rows);
  };

  const save = () => {
    setWasTried(true);
    if (!isUpToDate) {
      openRow(null);
      if (check.isError) void check.refetch();
      return;
    }
    if (chosen.length && hasAgreed) onSave(chosen.map(({ row }) => row));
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
      <AsyncContent
        data={check.data}
        error={check.error}
        onRetry={() => void check.refetch()}
        loadingLabel="Checking the rows…"
      >
        {() => (
          <>
            <FilterPills
              label="Filter imported candidates"
              value={view}
              onValueChange={(next) => {
                setView(next);
                openRow(null);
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
                onToggle={(key) => openRow(openKey === key ? null : key)}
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
              <p className="text-sm">
                Saving is free and sends nothing. 1 credit is used only when an interview starts.
              </p>
            </Panel>
          </>
        )}
      </AsyncContent>
    </div>
  );
}
