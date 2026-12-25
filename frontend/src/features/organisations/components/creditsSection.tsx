'use client';

import { CoinsIcon, PlusIcon } from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { PanelSkeleton } from '@/components/skeletons';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS, getPageCount } from '@/lib/pagination';

import { useCreditTransactions } from '../api/hooks/useCreditTransactions';
import { useOrganisationCredits } from '../api/hooks/useOrganisationCredits';
import type { CreditKind, CreditPack, CreditTransaction } from '../types';
import { CreditAdjustmentForm } from './creditAdjustmentForm';

const KINDS: Record<CreditKind, string> = {
  added: 'Added',
  used: 'Used',
  adjusted: 'Adjusted',
  expired: 'Expired',
  refunded: 'Refunded',
  cancelled: 'Cancelled',
};

const COLUMNS: DataTableColumn<CreditTransaction>[] = [
  { id: 'date', header: 'Date', isRowHeader: true, cell: (row) => formatDay(row.created_at) },
  { id: 'kind', header: 'Change', cell: (row) => <Badge variant="secondary">{KINDS[row.kind]}</Badge> },
  { id: 'plan', header: 'Plan', cell: (row) => row.plan_name },
  {
    id: 'details',
    header: 'Details',
    cell: ({ candidate_name, reason }) => (
      <span className="block wrap-break-word whitespace-normal @4xl:max-w-80">
        {[candidate_name, reason].filter(Boolean).join(': ') || <span className="text-muted-foreground">None</span>}
      </span>
    ),
  },
  {
    id: 'amount',
    header: 'Credits',
    align: 'end',
    cell: ({ amount }) => <strong className="tabular-nums">{amount > 0 ? `+${amount}` : amount}</strong>,
  },
];

function Pack({ pack }: { pack: CreditPack }) {
  const { plan_name, credits_left, credits_total, is_blocked, ends_at, starts_at } = pack;
  return (
    <li className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="min-w-0 font-bold wrap-break-word">{plan_name}</p>
        {is_blocked && <Badge variant="warning">Blocked: payment overdue</Badge>}
      </div>
      <p className="tabular-nums">
        <strong>{credits_left}</strong> of {credits_total} left
      </p>
      <ProgressBar
        value={credits_total ? (credits_left / credits_total) * 100 : 0}
        label={`Credits left of ${plan_name}`}
      />
      <p className="text-sm text-muted-foreground">
        From {formatDay(starts_at)}. {ends_at ? `Ends ${formatDay(ends_at)}.` : 'No end date.'}
      </p>
    </li>
  );
}

/** The running packs, the history of every credit and the adjustment pop-up. */
export function CreditsSection({ organisationId }: { organisationId: string }) {
  const credits = useOrganisationCredits(organisationId);
  const { page, pageSize, setPage, setPageSize } = usePagination(DEFAULT_ROWS);
  const history = useCreditTransactions(organisationId, { page, page_size: pageSize });
  const total = history.data?.total;
  useClampPage(history.isPlaceholderData ? undefined : total, DEFAULT_ROWS);
  const [isAdjusting, setIsAdjusting] = useState(false);

  return (
    <section aria-labelledby="credits-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="credits-title">Credits</h2>
        <Button type="button" variant="outline" onClick={() => setIsAdjusting(true)}>
          <PlusIcon aria-hidden />
          Adjust credits
        </Button>
      </div>

      <AsyncContent
        data={credits.data}
        error={credits.error}
        onRetry={() => void credits.refetch()}
        loadingLabel="Loading credits…"
        skeleton={<PanelSkeleton rows={3} />}
      >
        {({ credits_left, packs }) => (
          <Panel as="div">
            <p>
              <strong className="text-2xl tabular-nums">{credits_left}</strong> credits can be used now.
            </p>
            {packs.length ? (
              <ul aria-label="Running packs" className="grid gap-6 sm:grid-cols-2">
                {packs.map((pack) => (
                  <Pack key={pack.id} pack={pack} />
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground">No running credit packs.</p>
            )}
          </Panel>
        )}
      </AsyncContent>

      <h3>Credit history</h3>
      <DataTable
        caption="Credit history"
        stackWhenNarrow
        columns={COLUMNS}
        data={history.data?.items}
        getRowId={(row) => row.id}
        isPending={history.isPending || history.isPlaceholderData}
        error={history.error}
        onRetry={() => void history.refetch()}
        skeletonRows={3}
        emptyState={
          <EmptyState icon={<CoinsIcon />} title="No credit changes yet" description="Every change shows here." />
        }
      />
      <PageControls
        page={page}
        pageCount={total === undefined ? 1 : getPageCount(total, pageSize)}
        onPageChange={setPage}
        total={total}
        pageSize={pageSize}
        onPageSizeChange={setPageSize}
      />

      <Modal open={isAdjusting} onOpenChange={setIsAdjusting} title="Adjust credits">
        <CreditAdjustmentForm
          organisationId={organisationId}
          onDone={() => {
            notify.success('Credits adjusted.');
            setIsAdjusting(false);
          }}
        />
      </Modal>
    </section>
  );
}
