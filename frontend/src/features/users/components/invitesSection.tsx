'use client';

import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { PageControls } from '@/components/pageControls';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCancelInvite } from '../api/hooks/useCancelInvite';
import { useInvites } from '../api/hooks/useInvites';
import { useRenewInvite } from '../api/hooks/useRenewInvite';
import { teamSearchParams } from '../searchParams';
import type { Invite } from '../types';
import { InviteResultModal, type InviteResult } from './inviteResultModal';
import { InvitesTableView } from './invitesTableView';

export function InvitesSection() {
  const [{ status }] = useQueryStates(teamSearchParams);
  const { page, pageSize, setPage, setPageSize } = usePagination();
  const { data, error, isPending, isPlaceholderData, refetch } = useInvites({ status, page, page_size: pageSize });
  useClampPage(isPlaceholderData ? undefined : data?.total);
  const renewInvite = useRenewInvite();
  const cancelInvite = useCancelInvite();
  const { can } = usePermissions();

  const [result, setResult] = useState<InviteResult | null>(null);
  const [cancelling, setCancelling] = useState<Invite | null>(null);

  return (
    <>
      <InvitesTableView
        invites={data?.items}
        isPending={isPending}
        isRefreshing={isPlaceholderData}
        error={error}
        onRetry={() => void refetch()}
        actions={
          can('team.invite')
            ? {
                renewingId: renewInvite.isPending ? renewInvite.variables : undefined,
                onRenew: (invite) =>
                  renewInvite.mutate(invite.id, {
                    onSuccess: (link) => setResult({ invite: link, recipient: invite.email }),
                    onError: (mutationError) => notify.danger(mutationError.message),
                  }),
                onCancel: setCancelling,
              }
            : undefined
        }
      />

      <PageControls
        page={page}
        pageSize={pageSize}
        total={data?.total}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
      />

      <InviteResultModal result={result} onClose={() => setResult(null)} />

      <ConfirmDialog
        open={!!cancelling}
        onOpenChange={(open) => !open && setCancelling(null)}
        title="Cancel invite"
        description={cancelling ? `The link sent to ${cancelling.email} stops working at once.` : undefined}
        confirmLabel="Cancel invite"
        cancelLabel="Keep it"
        isConfirming={cancelInvite.isPending}
        onConfirm={() => {
          if (!cancelling) return;
          cancelInvite.mutate(cancelling.id, {
            onSuccess: () => {
              notify.success('Invite cancelled.');
              setCancelling(null);
            },
            onError: (mutationError) => notify.danger(mutationError.message),
          });
        }}
      />
    </>
  );
}
