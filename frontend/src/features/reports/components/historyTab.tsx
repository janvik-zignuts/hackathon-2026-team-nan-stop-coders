'use client';

import { HistoryIcon, MailIcon, ScaleIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { Modal, ModalCancel, ModalFooter } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { RowActions } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatRecent } from '@/lib/formatDate';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';

import { useDecisions } from '../api/hooks/useDecisions';
import { useHistory } from '../api/hooks/useHistory';
import { useMessages } from '../api/hooks/useMessages';
import { useResendMessage } from '../api/hooks/useResendMessage';
import { countOf, MESSAGE_STATUSES, OUTCOME_DISPLAY } from '../labels';
import { reportSearchParams, type HistoryView } from '../searchParams';
import type { Decision, HistoryItem, Message, Report } from '../types';

const VIEWS: { value: HistoryView; label: string }[] = [
  { value: 'decisions', label: 'Decisions' },
  { value: 'activity', label: 'What happened' },
  { value: 'emails', label: 'Emails' },
];

/** Needs `candidates.read`: the API gives interviewers none of it. */
export function HistoryTab({ report }: { report: Report }) {
  const [{ view }, setParams] = useQueryStates(reportSearchParams);
  const { resetPage } = usePagination();
  return (
    <div className="flex flex-col gap-4">
      <FilterPills
        label="Choose a list"
        options={VIEWS}
        value={view}
        onValueChange={(next) => {
          void setParams({ view: next });
          // The page number belongs to the list that was open.
          resetPage();
        }}
      />
      {view === 'decisions' && <DecisionList applicationId={report.id} />}
      {view === 'activity' && <ActivityList applicationId={report.id} />}
      {view === 'emails' && <EmailList report={report} />}
    </div>
  );
}

const DECISION_COLUMNS: DataTableColumn<Decision>[] = [
  {
    id: 'outcome',
    header: 'Decision',
    isRowHeader: true,
    cell: ({ outcome }) => <Badge variant={OUTCOME_DISPLAY[outcome].variant}>{OUTCOME_DISPLAY[outcome].label}</Badge>,
  },
  {
    id: 'reason',
    header: 'Reason',
    cell: ({ reason, unchecked_warnings }) => (
      <span className="block min-w-48 wrap-anywhere whitespace-pre-line">
        {reason || 'No reason given'}
        {unchecked_warnings > 0 && (
          <span className="block text-muted-foreground">
            With {countOf(unchecked_warnings, 'warning')} not checked at that time
          </span>
        )}
      </span>
    ),
  },
  { id: 'by', header: 'By', cell: ({ decided_by }) => decided_by ?? 'Former teammate' },
  { id: 'at', header: 'When', cell: ({ created_at }) => formatRecent(created_at) },
];

function DecisionList({ applicationId }: { applicationId: string }) {
  const { page, pageSize, setPage, setPageSize } = usePagination();
  const decisions = useDecisions(applicationId, { page, page_size: pageSize });
  useClampPage(decisions.isPlaceholderData ? undefined : decisions.data?.total);
  return (
    <>
      <DataTable
        caption="Decisions"
        columns={DECISION_COLUMNS}
        data={decisions.data?.items}
        getRowId={({ id }) => id}
        isPending={decisions.isPending}
        isRefreshing={decisions.isPlaceholderData}
        error={decisions.error}
        onRetry={() => void decisions.refetch()}
        skeletonRows={3}
        stackWhenNarrow
        emptyState={
          <EmptyState
            icon={<ScaleIcon />}
            title="No decisions yet"
            description="Each decision shows here, with its reason and who made it."
          />
        }
      />
      <PageControls
        page={page}
        pageSize={pageSize}
        total={decisions.data?.total}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
      />
    </>
  );
}

const ACTORS: Record<string, string> = { system: 'Automatic', candidate: 'The candidate' };

const ACTIVITY_COLUMNS: DataTableColumn<HistoryItem>[] = [
  { id: 'label', header: 'What happened', isRowHeader: true, cell: ({ label }) => label },
  { id: 'actor', header: 'By', cell: ({ actor }) => ACTORS[actor] ?? actor },
  { id: 'at', header: 'When', cell: ({ created_at }) => formatRecent(created_at) },
];

function ActivityList({ applicationId }: { applicationId: string }) {
  const { page, pageSize, setPage, setPageSize } = usePagination();
  const history = useHistory(applicationId, { page, page_size: pageSize });
  useClampPage(history.isPlaceholderData ? undefined : history.data?.total);
  return (
    <>
      <DataTable
        caption="What happened"
        columns={ACTIVITY_COLUMNS}
        data={history.data?.items}
        getRowId={({ id }) => id}
        isPending={history.isPending}
        isRefreshing={history.isPlaceholderData}
        error={history.error}
        onRetry={() => void history.refetch()}
        stackWhenNarrow
        emptyState={<EmptyState icon={<HistoryIcon />} title="Nothing happened yet" />}
      />
      <PageControls
        page={page}
        pageSize={pageSize}
        total={history.data?.total}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
      />
    </>
  );
}

function EmailList({ report }: { report: Report }) {
  const { page, pageSize, setPage, setPageSize } = usePagination();
  const messages = useMessages(report.id, { page, page_size: pageSize });
  useClampPage(messages.isPlaceholderData ? undefined : messages.data?.total);
  const resend = useResendMessage(report.id);
  const [open, setOpen] = useState<Message | null>(null);

  // The answer can take minutes, so the pop-up does not wait for it.
  const sendAgain = (messageId: string) => {
    setOpen(null);
    notify.info('Sending the email again…');
    resend.mutate(messageId, {
      onSuccess: (result) => {
        if (result === 'done') notify.success('The email was handled again. The list shows how it went.');
        else if (result === 'failed') notify.danger('The email could not be sent.');
        else notify.info('This takes longer than usual. Check the list again later.');
      },
      onError: ({ message }) => notify.danger(message),
    });
  };

  const columns: DataTableColumn<Message>[] = [
    {
      id: 'subject',
      header: 'Email',
      isRowHeader: true,
      cell: ({ subject }) => <span className="wrap-anywhere">{subject}</span>,
    },
    {
      id: 'status',
      header: 'Status',
      cell: ({ status }) => <Badge variant={MESSAGE_STATUSES[status].variant}>{MESSAGE_STATUSES[status].label}</Badge>,
    },
    { id: 'at', header: 'When', cell: ({ sent_at, created_at }) => formatRecent(sent_at ?? created_at) },
    {
      id: 'actions',
      header: 'Actions',
      align: 'end',
      isActions: true,
      cell: (message) => (
        <RowActions>
          <Button type="button" variant="outline" size="sm" onClick={() => setOpen(message)}>
            Read
            <span className="sr-only"> {message.subject}</span>
          </Button>
        </RowActions>
      ),
    },
  ];

  const canResend = !!open && open.status !== 'sent' && report.allowed.can_update;
  return (
    <>
      <DataTable
        caption="Emails to this candidate"
        columns={columns}
        data={messages.data?.items}
        getRowId={({ id }) => id}
        isPending={messages.isPending}
        isRefreshing={messages.isPlaceholderData}
        error={messages.error}
        onRetry={() => void messages.refetch()}
        skeletonRows={3}
        stackWhenNarrow
        emptyState={
          <EmptyState
            icon={<MailIcon />}
            title="No emails yet"
            description="Every email to this candidate shows here."
          />
        }
      />
      <PageControls
        page={page}
        pageSize={pageSize}
        total={messages.data?.total}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
      />
      <Modal
        open={!!open}
        onOpenChange={(next) => !next && setOpen(null)}
        title={open?.subject ?? 'Email'}
        description={open?.to_email ? `To ${open.to_email}` : undefined}
        size="lg"
      >
        {open && (
          <div className="flex flex-col gap-4">
            <Badge variant={MESSAGE_STATUSES[open.status].variant} className="self-start">
              {MESSAGE_STATUSES[open.status].label}
            </Badge>
            <p className="wrap-anywhere whitespace-pre-line">{open.body}</p>
            {canResend && (
              <ModalFooter>
                <ModalCancel>Close</ModalCancel>
                <Button type="button" disabled={resend.isPending} onClick={() => sendAgain(open.id)}>
                  Send again
                </Button>
              </ModalFooter>
            )}
          </div>
        )}
      </Modal>
    </>
  );
}
