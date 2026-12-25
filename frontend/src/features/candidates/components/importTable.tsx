import { Fragment, type ReactNode } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import type { ImportRow } from '../types';
import { ImportRowFields } from './importRowFields';

export type CheckedRow = {
  row: ImportRow;
  /** The candidate's name, or the row number in the file when it is missing. */
  title: string;
  /** What to correct. Empty when the row is ready, `null` when it is not checked yet. */
  problems: string[] | null;
  isChosen: boolean;
};

type ImportTableProps = {
  rows: CheckedRow[];
  openKey: number | null;
  jobTitles: string[];
  areAllChosen: boolean;
  onChooseAll: (isChosen: boolean) => void;
  onChoose: (key: number, isChosen: boolean) => void;
  onToggle: (key: number) => void;
  onChange: (key: number, patch: Partial<ImportRow>) => void;
};

const COLUMNS = [
  { header: 'Candidate', className: 'w-[22%]' },
  { header: 'Phone', className: 'w-[15%]' },
  { header: 'Position', className: 'w-[14%]' },
  { header: 'Experience', className: 'w-[11%]' },
  { header: 'Skills', className: 'w-[18%]' },
  { header: 'Status', className: 'w-[14%]' },
];
const checkboxClass = 'block size-6 accent-primary';

/** Rows open below themselves for editing. On small screens each row is a card. */
export function ImportTable({
  rows,
  openKey,
  jobTitles,
  areAllChosen,
  onChooseAll,
  onChoose,
  onToggle,
  onChange,
}: ImportTableProps) {
  return (
    <>
      <label className="flex min-h-11 items-center gap-3 font-bold panel:hidden">
        <input
          type="checkbox"
          className={checkboxClass}
          checked={areAllChosen}
          onChange={(event) => onChooseAll(event.target.checked)}
        />
        Choose all ready candidates
      </label>
      <div role="region" aria-label="Imported candidates" tabIndex={0} className="relative overflow-x-auto">
        <table
          role="table"
          aria-label="Imported candidates"
          className="w-full border-separate border-spacing-0 text-left max-panel:block panel:min-w-[61.25rem]"
        >
          <thead role="rowgroup" className="max-panel:hidden">
            <tr role="row" className="[&>th]:border-b [&>th]:px-3 [&>th]:py-2.5 [&>th]:text-sm">
              <th role="columnheader" scope="col" className="w-11">
                <input
                  type="checkbox"
                  aria-label="Choose all ready candidates"
                  className={checkboxClass}
                  checked={areAllChosen}
                  onChange={(event) => onChooseAll(event.target.checked)}
                />
              </th>
              {COLUMNS.map(({ header, className }) => (
                <th
                  key={header}
                  role="columnheader"
                  scope="col"
                  className={cn('font-bold text-muted-foreground', className)}
                >
                  {header}
                </th>
              ))}
              <th role="columnheader" scope="col">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody role="rowgroup" className="max-panel:flex max-panel:flex-col max-panel:gap-3">
            {rows.map(({ row, title, problems, isChosen }) => {
              const isOpen = row.key === openKey;
              return (
                <Fragment key={row.key}>
                  <tr
                    role="row"
                    className="animate-in duration-300 fade-in motion-reduce:animate-none max-panel:grid max-panel:grid-cols-[auto_minmax(0,1fr)] max-panel:gap-x-3 max-panel:gap-y-2.5 max-panel:rounded-xl max-panel:border max-panel:px-5 max-panel:py-4.5 panel:hover:bg-muted/50 panel:[&>*]:border-b panel:[&>*]:px-3 panel:[&>*]:py-3.5"
                  >
                    <td role="cell">
                      <input
                        type="checkbox"
                        aria-label={`Save ${title}`}
                        className={checkboxClass}
                        checked={isChosen}
                        disabled={problems?.length !== 0}
                        onChange={(event) => onChoose(row.key, event.target.checked)}
                      />
                    </td>
                    <th role="rowheader" scope="row" className="font-bold wrap-anywhere">
                      {title}
                      <span className="block text-sm font-normal text-muted-foreground">
                        {row.email.trim() || 'No email in the file'}
                      </span>
                    </th>
                    <LabelledCell label="Phone" className="tabular-nums panel:whitespace-nowrap">
                      {row.phone}
                    </LabelledCell>
                    <LabelledCell label="Position">{row.job}</LabelledCell>
                    <LabelledCell label="Experience">{row.experience}</LabelledCell>
                    <LabelledCell label="Skills">{row.skills}</LabelledCell>
                    <LabelledCell label="Status">
                      <span className="flex flex-col gap-0.5 max-panel:items-end">
                        <Badge variant={!problems ? 'secondary' : problems.length ? 'warning' : 'success'}>
                          {!problems ? 'Not checked' : problems.length ? 'Not ready' : 'Ready'}
                        </Badge>
                        <span className="text-sm">
                          {problems ? problems.join('. ') : 'Close the details to check it.'}
                        </span>
                      </span>
                    </LabelledCell>
                    <td role="cell" className="max-panel:col-span-2">
                      <Button
                        type="button"
                        variant="ghost"
                        className="px-3 max-panel:-ml-3"
                        aria-expanded={isOpen}
                        aria-label={`Edit ${title}`}
                        onClick={() => onToggle(row.key)}
                      >
                        Edit
                      </Button>
                    </td>
                  </tr>
                  {isOpen && (
                    <tr role="row" className="max-panel:block">
                      <td
                        role="cell"
                        colSpan={COLUMNS.length + 2}
                        className="bg-muted p-5 max-panel:block max-panel:rounded-xl panel:border-b"
                      >
                        <ImportRowFields
                          row={row}
                          title={title}
                          jobTitles={jobTitles}
                          onChange={(patch) => onChange(row.key, patch)}
                          onClose={() => onToggle(row.key)}
                        />
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** A cell with its column name beside it on small screens, where there is no header row. */
function LabelledCell({ label, className, children }: { label: string; className?: string; children: ReactNode }) {
  return (
    <td
      role="cell"
      className={cn('max-panel:col-span-2 max-panel:flex max-panel:justify-between max-panel:gap-4', className)}
    >
      <span className="text-muted-foreground panel:hidden">{label}</span>
      <span className="min-w-0 wrap-anywhere max-panel:text-right">{children}</span>
    </td>
  );
}
