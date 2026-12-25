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

  const columns: DataTableColumn<CheckRow>[] = [
    {
      key: 'number',
      header: 'No.',
      width: '6%',
      cell: (_row, index) => (
        <>
          <span className="panel:hidden">Check </span>
          {index + 1}
        </>
      ),
    },
    {
      key: 'input',
      header: inputName,
      width: '36%',
      cell: (_row, index) => (
        <Input
          className="font-mono text-[0.9375rem]"
          autoComplete="off"
          spellCheck={false}
          aria-label={`${inputName} for check ${index + 1}`}
          {...register(`checks.${index}.input`, { onChange: onEdit })}
        />
      ),
    },
    {
      key: 'expected',
      header: 'Answer',
      width: '14%',
      cell: (_row, index) => (
        <Input
          className="font-mono text-[0.9375rem]"
          autoComplete="off"
          spellCheck={false}
          aria-label={`Answer for check ${index + 1}`}
          {...register(`checks.${index}.expected`, { onChange: onEdit })}
        />
      ),
    },
    {
      key: 'visibility',
      header: 'Candidate sees',
      width: '18%',
      cell: (_row, index) => (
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
              className="max-panel:w-36"
              aria-label={`Who sees check ${index + 1}`}
            />
          )}
        />
      ),
    },
    {
      key: 'result',
      header: 'Model answer',
      width: '18%',
      cell: ({ id }) => {
        if (run.status === 'notRun') return <Badge variant="secondary">Not run</Badge>;
        const failure = run.failures[id];
        return failure ? (
          <Badge variant="destructive" className="shrink break-all whitespace-normal">
            {failure}
          </Badge>
        ) : (
          <Badge variant="success">Matches</Badge>
        );
      },
    },
    {
      key: 'remove',
      header: 'Remove',
      hideHeader: true,
      width: '8%',
      cell: (_row, index) => (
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
      label="Checks"
      columns={columns}
      rows={rows}
      getKey={({ id }) => id}
      minWidthClassName="panel:min-w-[53rem]"
    />
  );
}
