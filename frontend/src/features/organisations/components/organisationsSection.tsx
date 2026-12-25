'use client';

import { format } from 'date-fns';
import { MailIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { InviteLinkView } from '@/components/inviteLinkView';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { copyLink } from '@/lib/copyLink';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { getPageCount } from '@/lib/pagination';

import { useOrganisations } from '../api/hooks/useOrganisations';
import { useRemoveOrganisation } from '../api/hooks/useRemoveOrganisation';
import { useRenewOrganisationInvite } from '../api/hooks/useRenewOrganisationInvite';
import { organisationSearchParams } from '../searchParams';
import type { Organisation, OrganisationInvite, OwnerInviteLink } from '../types';
import { ApproveOrganisationForm } from './approveOrganisationForm';
import { InviteOrganisationForm } from './inviteOrganisationForm';
import { OrganisationFilters } from './organisationFilters';
import { OrganisationsHeader } from './organisationsHeader';
import { OrganisationsTableView } from './organisationsTableView';
import { RejectOrganisationForm } from './rejectOrganisationForm';

type Review = { action: 'approve' | 'reject'; organisation: Organisation };
type InviteAction = { action: 'resend' | 'cancel'; organisation: Organisation };

/** What to do with a link that was just made. */
const describeLink = ({ email_sent, expires_at }: OwnerInviteLink) =>
  `${
    email_sent
      ? 'The invite was emailed to the owner.'
      : 'The email could not be sent. Copy this link and send it to the owner.'
  } The link is shown only once and expires on ${format(new Date(expires_at), 'd MMM yyyy')}.`;

// The only file here that knows about both the data and the view.
export function OrganisationsSection() {
  const { page, pageSize, setPage, resetPage } = usePagination();
  const [{ search, status }, setFilters] = useQueryStates(organisationSearchParams);
  const { data, error, isPending, isPlaceholderData, refetch } = useOrganisations({
    page,
    page_size: pageSize,
    search: search.trim().slice(0, 200),
    status,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total);

  const [isInviting, setIsInviting] = useState(false);
  const [invite, setInvite] = useState<OrganisationInvite | null>(null);
  const [review, setReview] = useState<Review | null>(null);

  const closeInvite = () => {
    setIsInviting(false);
    setInvite(null);
  };

  const finishReview = (message: string) => {
    notify.success(message);
    setReview(null);
  };

  const renewInvite = useRenewOrganisationInvite();
  const removeOrganisation = useRemoveOrganisation();
  const [inviteAction, setInviteAction] = useState<InviteAction | null>(null);
  const [renewed, setRenewed] = useState<OwnerInviteLink | null>(null);

  // 404 and 409: it changed elsewhere, so asking again cannot work. Other failures can be retried.
  const failInviteAction = (failure: Error) => {
    notify.danger(failure.message);
    if (failure instanceof ApiError && (failure.status === 404 || failure.status === 409)) setInviteAction(null);
  };

  const resendInvite = (id: string) =>
    renewInvite.mutate(id, {
      onSuccess: (link) => {
        setInviteAction(null);
        setRenewed(link);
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
          <p>They get a link by email to register and sign in.</p>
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
          isPending={isPending}
          isRefreshing={isPlaceholderData}
          isFiltered={!!search || !!status}
          error={error}
          onRetry={() => void refetch()}
          onApprove={(organisation) => setReview({ action: 'approve', organisation })}
          onReject={(organisation) => setReview({ action: 'reject', organisation })}
          onResendInvite={(organisation) => setInviteAction({ action: 'resend', organisation })}
          onCancelInvite={(organisation) => setInviteAction({ action: 'cancel', organisation })}
        />

        <PageControls page={page} pageCount={data ? getPageCount(data.total, pageSize) : 1} onPageChange={setPage} />
      </div>

      <Modal
        open={isInviting}
        onOpenChange={(open) => !open && closeInvite()}
        title={invite ? 'Invite created' : 'Invite an organisation'}
        description={invite ? describeLink(invite) : 'The owner sets up their account from the link in the email.'}
        size={invite ? 'md' : 'lg'}
      >
        {invite ? (
          <InviteLinkView
            link={invite.invite_link}
            onCopy={() => void copyLink(invite.invite_link)}
            onDone={closeInvite}
          />
        ) : (
          <InviteOrganisationForm onInvited={setInvite} />
        )}
      </Modal>

      <Modal
        open={review?.action === 'approve'}
        onOpenChange={(open) => !open && setReview(null)}
        title="Approve request"
        size="lg"
        description={review ? `${review.organisation.name} becomes active and its owner can sign in.` : undefined}
      >
        {review && (
          <ApproveOrganisationForm
            id={review.organisation.id}
            onApproved={() => finishReview('Organisation approved.')}
          />
        )}
      </Modal>

      <Modal
        open={review?.action === 'reject'}
        onOpenChange={(open) => !open && setReview(null)}
        title="Reject request"
        description={review ? `${review.organisation.name} cannot sign in. You can still approve it later.` : undefined}
      >
        {review && (
          <RejectOrganisationForm id={review.organisation.id} onRejected={() => finishReview('Request rejected.')} />
        )}
      </Modal>

      <ConfirmDialog
        open={inviteAction?.action === 'resend'}
        onOpenChange={(open) => !open && setInviteAction(null)}
        title="Resend invite"
        description={
          inviteAction
            ? `The owner of ${inviteAction.organisation.name} gets a new link by email. The old link stops working.`
            : undefined
        }
        confirmLabel="Resend invite"
        confirmVariant="default"
        isConfirming={renewInvite.isPending}
        onConfirm={() => inviteAction && resendInvite(inviteAction.organisation.id)}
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

      <Modal
        open={!!renewed}
        onOpenChange={(open) => !open && setRenewed(null)}
        title="New invite link"
        description={renewed ? describeLink(renewed) : undefined}
      >
        {renewed && (
          <InviteLinkView
            link={renewed.invite_link}
            onCopy={() => void copyLink(renewed.invite_link)}
            onDone={() => setRenewed(null)}
          />
        )}
      </Modal>
    </>
  );
}
