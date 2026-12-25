'use client';

import { MailIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { FormSkeleton } from '@/components/skeletons';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS, getPageCount } from '@/lib/pagination';

import { useOrganisation } from '../api/hooks/useOrganisation';
import { useOrganisations } from '../api/hooks/useOrganisations';
import { useRemoveOrganisation } from '../api/hooks/useRemoveOrganisation';
import { useRenewOrganisationInvite } from '../api/hooks/useRenewOrganisationInvite';
import { organisationSearchParams } from '../searchParams';
import type { Organisation } from '../types';
import { EditOrganisationForm } from './editOrganisationForm';
import { OrganisationActionDialogs, type OrganisationAction } from './organisationActionDialogs';
import { InviteOrganisationForm } from './inviteOrganisationForm';
import { InviteResultModal, type InviteResult } from './inviteResultModal';
import { OrganisationFilters } from './organisationFilters';
import { OrganisationsHeader } from './organisationsHeader';
import { OrganisationsTableView } from './organisationsTableView';

type InviteAction = { action: 'resend' | 'cancel'; organisation: Organisation };

// The only file here that knows about both the data and the view.
export function OrganisationsSection() {
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination(DEFAULT_ROWS);
  const [{ search, status }, setFilters] = useQueryStates(organisationSearchParams);
  const { data, error, isPending, isPlaceholderData, refetch } = useOrganisations({
    page,
    page_size: pageSize,
    search: search.trim().slice(0, 200),
    status,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  const [isInviting, setIsInviting] = useState(false);
  const [result, setResult] = useState<InviteResult | null>(null);

  const renewInvite = useRenewOrganisationInvite();
  const removeOrganisation = useRemoveOrganisation();
  const [inviteAction, setInviteAction] = useState<InviteAction | null>(null);

  // The organisation stays set while its pop-up closes, so the text in it does not change.
  const [picked, setPicked] = useState<{ action: OrganisationAction | null; organisation: Organisation } | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const editing = useOrganisation(editingId);

  // 404 and 409: it changed elsewhere, so asking again cannot work. Other failures can be retried.
  const failInviteAction = (failure: Error) => {
    notify.danger(failure.message);
    if (failure instanceof ApiError && (failure.status === 404 || failure.status === 409)) setInviteAction(null);
  };

  const resendInvite = ({ id, name }: Organisation) =>
    renewInvite.mutate(id, {
      onSuccess: (link) => {
        setInviteAction(null);
        setResult({ invite: link, recipient: `the admin of ${name}` });
      },
      onError: failInviteAction,
    });

  const cancelInvite = (id: string) =>
    removeOrganisation.mutate(id, {
      onSuccess: () => {
        notify.success('Invite cancelled.');
        setInviteAction(null);
      },
      onError: failInviteAction,
    });

  return (
    <>
      <OrganisationsHeader total={data?.total} />

      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl bg-primary p-5 text-primary-foreground md:p-6">
        <div className="space-y-1">
          <h2>Invite an organisation</h2>
          <p>Its admin gets a link by email to set a password.</p>
        </div>
        <Button
          type="button"
          variant="sun"
          className="focus-visible:outline-primary-foreground"
          onClick={() => setIsInviting(true)}
        >
          <MailIcon aria-hidden />
          Invite organisation
        </Button>
      </section>

      <div className="flex flex-col gap-4">
        <OrganisationFilters
          search={search}
          status={status}
          onSearchChange={(value) => {
            void setFilters({ search: value || null });
            resetPage();
          }}
          onStatusChange={(value) => {
            void setFilters({ status: value });
            resetPage();
          }}
        />

        <OrganisationsTableView
          organisations={data?.items}
          isPending={isPending || isPlaceholderData}
          isFiltered={!!search || !!status}
          error={error}
          onRetry={() => void refetch()}
          onEdit={(organisation) => setEditingId(organisation.id)}
          onAction={(action, organisation) => setPicked({ action, organisation })}
          onResendInvite={(organisation) => setInviteAction({ action: 'resend', organisation })}
          onCancelInvite={(organisation) => setInviteAction({ action: 'cancel', organisation })}
        />

        <PageControls
          page={page}
          pageCount={data ? getPageCount(data.total, pageSize) : 1}
          onPageChange={setPage}
          total={data?.total}
          pageSize={pageSize}
          onPageSizeChange={setPageSize}
        />
      </div>

      <Modal
        open={isInviting}
        onOpenChange={setIsInviting}
        title="Invite an organisation"
        description="The admin sets a password from the link in the email."
        size="lg"
      >
        <InviteOrganisationForm
          onInvited={(invite, email) => {
            setIsInviting(false);
            setResult({ invite, recipient: email });
          }}
        />
      </Modal>

      <ConfirmDialog
        open={inviteAction?.action === 'resend'}
        onOpenChange={(open) => !open && setInviteAction(null)}
        title="Resend invite"
        description={
          inviteAction
            ? `The admin of ${inviteAction.organisation.name} gets a new link by email. The old link stops working.`
            : undefined
        }
        confirmLabel="Resend invite"
        confirmVariant="default"
        isConfirming={renewInvite.isPending}
        onConfirm={() => inviteAction && resendInvite(inviteAction.organisation)}
      />

      <ConfirmDialog
        open={inviteAction?.action === 'cancel'}
        onOpenChange={(open) => !open && setInviteAction(null)}
        title="Cancel invite"
        description={
          inviteAction
            ? `${inviteAction.organisation.name} is removed from the list and its invite link stops working.`
            : undefined
        }
        confirmLabel="Cancel invite"
        cancelLabel="Keep invite"
        isConfirming={removeOrganisation.isPending}
        onConfirm={() => inviteAction && cancelInvite(inviteAction.organisation.id)}
      />

      <InviteResultModal result={result} onClose={() => setResult(null)} />

      <OrganisationActionDialogs
        action={picked?.action ?? null}
        organisation={picked?.organisation ?? null}
        onClose={() => setPicked((current) => current && { ...current, action: null })}
      />

      <Modal open={!!editingId} onOpenChange={(open) => !open && setEditingId(null)} title="Edit organisation">
        <AsyncContent
          data={editing.data}
          error={editing.error}
          onRetry={() => void editing.refetch()}
          skeleton={<FormSkeleton fields={5} />}
        >
          {(organisation) => (
            <EditOrganisationForm
              organisation={organisation}
              onUpdated={() => {
                notify.success('Organisation updated.');
                setEditingId(null);
              }}
            />
          )}
        </AsyncContent>
      </Modal>
    </>
  );
}
