import { DataTable, type DataTableColumn } from '@/components/dataTable';

import { getOverallPoints } from '../score';
import { roundNames, type Report } from '../types';

type Row = { key: string; name: string; score: number; weight: number; points: number; isTotal: boolean };

const COLUMNS: DataTableColumn<Row>[] = [
  {
    key: 'round',
    header: 'Round',
    width: '34%',
    cell: ({ name, isTotal }) => (isTotal ? <span className="font-extrabold">{name}</span> : name),
  },
  {
    key: 'score',
    header: 'Score',
    width: '22%',
    align: 'right',
    // On wide screens the points beside it already give the total.
    cell: ({ score, isTotal }) => <span className={isTotal ? 'panel:sr-only' : undefined}>{score} of 100</span>,
  },
  {
    key: 'weight',
    header: 'Weight',
    width: '22%',
    align: 'right',
    cell: ({ weight, isTotal }) => <span className={isTotal ? 'font-extrabold' : undefined}>{weight}%</span>,
  },
  {
    key: 'points',
    header: 'Points',
    width: '22%',
    align: 'right',
    cell: ({ points, score, isTotal }) =>
      isTotal ? (
        <span className="font-extrabold">
          {points.toFixed(1)}, shown as {score}
        </span>
      ) : (
        points.toFixed(1)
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
  return <DataTable label="How the score adds up" columns={COLUMNS} rows={rows} getKey={({ key }) => key} />;
}
