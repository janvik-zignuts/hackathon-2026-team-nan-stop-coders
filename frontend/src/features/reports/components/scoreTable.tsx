import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { cn } from '@/lib/utils';

import { getOverallPoints } from '../score';
import { roundNames, type Report } from '../types';

type Row = { key: string; name: string; score: number; weight: number; points: number; isTotal: boolean };

const COLUMNS: DataTableColumn<Row>[] = [
  {
    id: 'round',
    header: 'Round',
    isRowHeader: true,
    cell: ({ name, isTotal }) => (isTotal ? <span className="font-extrabold">{name}</span> : name),
  },
  {
    id: 'score',
    header: 'Score',
    align: 'end',
    // The points beside it already show the total.
    cell: ({ score, isTotal }) => <span className={isTotal ? 'sr-only' : 'tabular-nums'}>{score} of 100</span>,
  },
  {
    id: 'weight',
    header: 'Weight',
    align: 'end',
    cell: ({ weight, isTotal }) => <span className={cn('tabular-nums', isTotal && 'font-extrabold')}>{weight}%</span>,
  },
  {
    id: 'points',
    header: 'Points',
    align: 'end',
    cell: ({ points, score, isTotal }) => (
      <span className={cn('tabular-nums', isTotal && 'font-extrabold')}>
        {points.toFixed(1)}
        {isTotal && `, shown as ${score}`}
      </span>
    ),
  },
];

export function ScoreTable({ rounds }: Pick<Report, 'rounds'>) {
  const total = getOverallPoints(rounds);
  const rows: Row[] = [
    ...rounds.map(({ code, score, weight }) => ({
      key: code,
      name: roundNames[code],
      score,
      weight,
      points: (score * weight) / 100,
      isTotal: false,
    })),
    {
      key: 'total',
      name: 'Overall',
      score: Math.round(total),
      weight: rounds.reduce((sum, { weight }) => sum + weight, 0),
      points: total,
      isTotal: true,
    },
  ];
  return (
    <DataTable
      caption="How the score adds up"
      columns={COLUMNS}
      data={rows}
      getRowId={({ key }) => key}
      emptyState={null}
    />
  );
}
