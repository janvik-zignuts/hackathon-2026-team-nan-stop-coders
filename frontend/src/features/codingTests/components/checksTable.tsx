'use client';

import { XIcon } from 'lucide-react';
import { Controller, useFormContext, type UseFieldArrayReturn } from 'react-hook-form';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { SelectBox } from '@/components/selectBox';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

import type { ProblemInput } from '../schema';

type CheckRow = UseFieldArrayReturn<ProblemInput, 'checks'>['fields'][number];
type IndexedRow = CheckRow & { index: number };

export type RunState =
  | { status: 'notRun' }
  /** The failing checks by row ID. A row that is missing here passed. */
  | { status: 'ran'; failures: Record<string, string> };

const visibilityOptions = [
  { value: 'shown', label: 'Shown' },
  { value: 'hidden', label: 'Hidden' },
];

type ChecksTableProps = {
  rows: CheckRow[];
  /** What the input holds, such as "Orders". */
  inputName: string;
  run: RunState;
  /** An input or an answer changed, so the last run no longer counts. */
  onEdit: () => void;
  onRemove: (index: number) => void;
};

/** The checks of the problem form. Use inside its FormProvider. */
export function ChecksTable({ rows, inputName, run, onEdit, onRemove }: ChecksTableProps) {
  const { control, register } = useFormContext<ProblemInput>();

  const columns: DataTableColumn<IndexedRow>[] = [
    {
      id: 'number',
      header: 'No.',
      isRowHeader: true,
      cell: ({ index }) => index + 1,
    },
    {
      id: 'input',
      header: inputName,
      cell: ({ index }) => (
        <Input
          className="min-w-64 font-mono text-[0.9375rem]"
          autoComplete="off"
          spellCheck={false}
          aria-label={`${inputName} for check ${index + 1}`}
          {...register(`checks.${index}.input`, { onChange: onEdit })}
        />
      ),
    },
    {
      id: 'expected',
      header: 'Answer',
      cell: ({ index }) => (
        <Input
          className="min-w-28 font-mono text-[0.9375rem]"
          autoComplete="off"
          spellCheck={false}
          aria-label={`Answer for check ${index + 1}`}
          {...register(`checks.${index}.expected`, { onChange: onEdit })}
        />
      ),
    },
    {
      id: 'visibility',
      header: 'Candidate sees',
      cell: ({ index }) => (
        <Controller
          control={control}
          name={`checks.${index}.isVisible`}
          render={({ field }) => (
            <SelectBox
              ref={field.ref}
              options={visibilityOptions}
              value={field.value ? 'shown' : 'hidden'}
              onValueChange={(value) => field.onChange(value === 'shown')}
              onBlur={field.onBlur}
              className="min-w-32"
              aria-label={`Who sees check ${index + 1}`}
            />
          )}
        />
      ),
    },
    {
      id: 'result',
      header: 'Model answer',
      cell: ({ id }) => {
        if (run.status === 'notRun') return <Badge variant="secondary">Not run</Badge>;
        const failure = run.failures[id];
        return failure ? (
          <Badge variant="destructive" className="max-w-60 shrink break-all whitespace-normal">
            {failure}
          </Badge>
        ) : (
          <Badge variant="success">Matches</Badge>
        );
      },
    },
    {
      id: 'actions',
      header: 'Actions',
      align: 'end',
      cell: ({ index }) => (
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={`Remove check ${index + 1}`}
          disabled={rows.length === 1}
          onClick={() => onRemove(index)}
        >
          <XIcon aria-hidden />
        </Button>
      ),
    },
  ];

  return (
    <DataTable
      caption="Checks"
      columns={columns}
      data={rows.map((row, index) => ({ ...row, index }))}
      getRowId={({ id }) => id}
      emptyState={null}
    />
  );
}
