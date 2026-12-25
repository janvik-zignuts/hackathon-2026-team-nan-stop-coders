'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Modal } from '@/components/modal';

import { useAccessOptions } from '../api/hooks/useAccessOptions';
import { useRoles } from '../api/hooks/useRoles';
import { InviteMemberForm } from './inviteMemberForm';
import { InviteResultModal, type InviteResult } from './inviteResultModal';

/** Mounted only while open, so every invite starts empty. */
export function InviteMemberModal({ onClose }: { onClose: () => void }) {
  const roles = useRoles();
  const access = useAccessOptions();
  const [result, setResult] = useState<InviteResult | null>(null);
  const data = roles.data && access.data ? { roles: roles.data.items, modules: access.data.modules } : undefined;

  if (result) return <InviteResultModal result={result} onClose={onClose} />;

  return (
    <Modal
      open
      onOpenChange={(open) => !open && onClose()}
      title="Invite a member"
      description="They get a link to join your organisation."
    >
      <AsyncContent
        data={data}
        error={roles.error ?? access.error}
        onRetry={() => {
          void roles.refetch();
          void access.refetch();
        }}
        loadingLabel="Loading roles…"
      >
        {(loaded) => <InviteMemberForm {...loaded} onInvited={setResult} />}
      </AsyncContent>
    </Modal>
  );
}
