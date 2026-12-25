'use client';

import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Chip } from '@/components/chip';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { ApiError } from '@/lib/api/errors';
import { useAuth } from '@/lib/auth/useAuth';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS, getPageCount } from '@/lib/pagination';

import { useSendPasswordReset } from '../api/hooks/useSendPasswordReset';
import { useSetUserActive } from '../api/hooks/useSetUserActive';
import { useUser } from '../api/hooks/useUser';
import { useUsers } from '../api/hooks/useUsers';
import { platformUserSearchParams } from '../searchParams';
import type { PlatformUser, UserAction, UserStatus } from '../types';
import { UserDetailsView } from './userDetailsView';
import { UserFilters } from './userFilters';
import { UsersHeader } from './usersHeader';
import { UsersTableView } from './usersTableView';
import { DetailsSkeleton } from '@/components/skeletons';

type Pending = { action: UserAction; user: PlatformUser };

function describe({ action, user }: Pending) {
  if (action === 'activate') {
    return {
      title: 'Activate user',
      description: `${user.name} can sign in again with their old password.`,
      confirmLabel: 'Activate',
    };
  }
  if (action === 'reset') {
    return {
      title: 'Send password reset',
      description: `A link to set a new password is emailed to ${user.email}. At most one email a minute can be sent.`,
      confirmLabel: 'Send email',
    };
  }
  const owned = user.organisation?.is_owner ? user.organisation.name : null;
  return {
    title: 'Deactivate user',
    description: `${user.name} is signed out everywhere at once and cannot sign in.${
      owned ? ` They own ${owned}, which keeps working. Transfer its ownership if needed.` : ''
    }`,
    confirmLabel: 'Deactivate',
  };
}

export function UsersSection() {
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination(DEFAULT_ROWS);
  const [{ search, status, organisation_id: organisationId, user: openId }, setParams] =
    useQueryStates(platformUserSearchParams);
  const { data, error, isPending, isPlaceholderData, refetch } = useUsers({
    page,
    page_size: pageSize,
    search: search.trim().slice(0, 200),
    status,
    organisation_id: organisationId,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  const { session } = useAuth();
  const ownId = session?.user.id;

  const details = useUser(openId);
  const setUserActive = useSetUserActive();
  const sendReset = useSendPasswordReset();
  const [pending, setPending] = useState<Pending | null>(null);

  const changeFilter = (patch: { search?: string | null; status?: UserStatus | null; organisation_id?: null }) => {
    void setParams(patch);
    resetPage();
  };

  // One pop-up at a time: the details close before the question is asked.
  const ask = (action: UserAction, user: PlatformUser) => {
    if (openId) void setParams({ user: null });
    setPending({ action, user });
  };

  const confirm = ({ action, user }: Pending) => {
    const callbacks = {
      onSuccess: () => {
        notify.success(
          action === 'reset'
            ? `Password reset emailed to ${user.email}.`
            : `${user.name} is ${action === 'activate' ? 'active' : 'deactivated'}.`,
        );
        setPending(null);
      },
      onError: (failure: Error) => {
        notify.danger(failure.message);
        // It changed elsewhere, so asking again cannot work.
        if (failure instanceof ApiError && (failure.status === 404 || failure.status === 409)) setPending(null);
      },
    };
    if (action === 'reset') sendReset.mutate(user.id, callbacks);
    else setUserActive.mutate({ id: user.id, isActive: action === 'activate' }, callbacks);
  };

  const question = pending ? describe(pending) : null;
  // The name comes with the rows; with none, the filter is still shown and can be cleared.
  const organisationName = data?.items.find(({ organisation }) => organisation?.id === organisationId)?.organisation
    ?.name;

  return (
    <>
      <UsersHeader />

      <div className="flex flex-col gap-4">
        <UserFilters
          search={search}
          status={status}
          onSearchChange={(value) => changeFilter({ search: value || null })}
          onStatusChange={(value) => changeFilter({ status: value })}
        />

        {organisationId && (
          <div className="flex">
            <Chip onRemove={() => changeFilter({ organisation_id: null })} removeLabel="Clear the organisation filter">
              <span className="min-w-0 wrap-break-word">Organisation: {organisationName ?? 'selected'}</span>
            </Chip>
          </div>
        )}

        <UsersTableView
          users={data?.items}
          isPending={isPending}
          isRefreshing={isPlaceholderData}
          isFiltered={!!search || !!status || !!organisationId}
          error={error}
          onRetry={() => void refetch()}
          onClearFilters={() => changeFilter({ search: null, status: null, organisation_id: null })}
          ownId={ownId}
          onView={(user) => void setParams({ user: user.id })}
          onAction={ask}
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
        open={!!openId}
        onOpenChange={(open) => !open && void setParams({ user: null })}
        title={details.data?.name ?? 'User details'}
      >
        <AsyncContent
          data={details.data}
          error={details.error}
          onRetry={() => void details.refetch()}
          skeleton={<DetailsSkeleton rows={6} />}
        >
          {(user) => (
            <UserDetailsView user={user} isOwnAccount={user.id === ownId} onAction={(action) => ask(action, user)} />
          )}
        </AsyncContent>
      </Modal>

      <ConfirmDialog
        open={!!pending}
        onOpenChange={(open) => !open && setPending(null)}
        title={question?.title ?? ''}
        description={question?.description}
        confirmLabel={question?.confirmLabel}
        confirmVariant={pending?.action === 'deactivate' ? 'destructive' : 'default'}
        isConfirming={setUserActive.isPending || sendReset.isPending}
        onConfirm={() => pending && confirm(pending)}
      />
    </>
  );
}
