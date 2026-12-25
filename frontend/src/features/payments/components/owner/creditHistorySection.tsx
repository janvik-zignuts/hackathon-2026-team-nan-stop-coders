'use client';

import { CoinsIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { PageControls } from '@/components/pageControls';
import { formatDateTime } from '@/lib/formatDate';
import { cn } from '@/lib/utils';

import { useCreditHistory } from '../../api/hooks/useCreditHistory';
import { describeCreditChange } from '../../display';
import type { CreditChange } from '../../types';
import { useOwnBillingParams } from '../../useOwnBillingParams';
import { LIST_ROWS } from './listRows';

const COLUMNS: DataTableColumn<CreditChange>[] = [
  {
    id: 'what',
    header: 'What happened',
    isRowHeader: true,
    cell: (change) => (
      <span className="block wrap-break-word">
        {describeCreditChange(change)}
        {/* Only a correction needs its reason: the other kinds say it themselves. */}
        {change.kind === 'adjusted' && change.reason && (
          <span className="block font-normal text-muted-foreground">{change.reason}</span>
        )}
      </span>
    ),
  },
  { id: 'plan', header: 'Plan', cell: ({ plan_name }) => plan_name },
  { id: 'date', header: 'Date', cell: ({ created_at }) => formatDateTime(created_at) },
  {
    id: 'credits',
    header: 'Credits',
    align: 'end',
    cell: ({ amount }) => (
      <strong className={cn('tabular-nums', amount > 0 && 'text-success-foreground')}>
        {amount > 0 ? `+${amount}` : `−${Math.abs(amount)}`}
      </strong>
    ),
  },
];

export function CreditHistorySection() {
  const { params, setPage, setPageSize } = useOwnBillingParams();
  const page = params.history_page;
  const pageSize = params.history_rows;
  const { data, error, isPending, isPlaceholderData, refetch } = useCreditHistory({ page, page_size: pageSize });

  return (
    <section aria-labelledby="credit-history-title" className="flex flex-col gap-4">
      {/* The tab shows this name already. */}
      <h2 id="credit-history-title" className="sr-only">
        Credit history
      </h2>
      <DataTable
        caption="Credit history"
        stackWhenNarrow
        columns={COLUMNS}
        data={data?.items}
        getRowId={({ id }) => id}
        isPending={isPending || isPlaceholderData}
        error={error}
        onRetry={() => void refetch()}
        skeletonRows={LIST_ROWS}
        emptyState={
          <EmptyState icon={<CoinsIcon />} title="No credit changes yet" description="Every change shows here." />
        }
      />
      <PageControls
        page={page}
        pageSize={pageSize}
        total={data?.total}
        onPageChange={setPage('history_page')}
        onPageSizeChange={setPageSize('history_page')}
      />
    </section>
  );
}
