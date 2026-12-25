import Link from 'next/link';

import { DataTable, NameCell, type DataTableColumn } from '@/components/dataTable';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { candidateStatusDisplay } from '@/lib/candidateStatus';
import { formatRecent } from '@/lib/formatDate';

import type { RecentInterview } from '../types';

const COLUMNS: DataTableColumn<RecentInterview>[] = [
  {
    key: 'candidate',
    header: 'Candidate',
    width: '28%',
    cell: ({ name, jobTitle }) => <NameCell name={name} detail={jobTitle} />,
  },
  { key: 'finished', header: 'Finished', width: '20%', cell: ({ finishedAt }) => formatRecent(finishedAt) },
  { key: 'score', header: 'Score', width: '16%', align: 'right', cell: ({ score }) => `${score} of 100` },
  {
    key: 'status',
    header: 'Status',
    width: '20%',
    cell: ({ status }) => {
      const { label, variant } = candidateStatusDisplay[status];
      return <Badge variant={variant}>{label}</Badge>;
    },
  },
  {
    key: 'actions',
    header: 'Actions',
    hideHeader: true,
    width: '16%',
    cell: ({ candidateId, name }) => (
      <Button variant="ghost" className="px-3" nativeButton={false} render={<Link href={`/reports/${candidateId}`} />}>
        Open report<span className="sr-only"> of {name}</span>
      </Button>
    ),
  },
];

export const RecentInterviewsTable = ({ interviews }: { interviews: RecentInterview[] }) => (
  <DataTable label="Recent interviews" columns={COLUMNS} rows={interviews} getKey={({ candidateId }) => candidateId} />
);
