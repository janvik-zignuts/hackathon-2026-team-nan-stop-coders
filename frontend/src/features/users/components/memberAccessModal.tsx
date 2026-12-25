'use client';

import { AsyncContent } from '@/components/asyncContent';
import { Modal } from '@/components/modal';

import { useAccessOptions } from '../api/hooks/useAccessOptions';
import { useRoles } from '../api/hooks/useRoles';
import type { Member } from '../types';
import { MemberModulesForm } from './memberModulesForm';
import { MemberRolesForm } from './memberRolesForm';

export type MemberAccess = { kind: 'roles' | 'modules'; member: Member };

const TITLES = { roles: 'Change roles', modules: 'Module access' };

export function MemberAccessModal({ access, onClose }: { access: MemberAccess; onClose: () => void }) {
  const roles = useRoles();
  const options = useAccessOptions();
  const data = roles.data && options.data ? { roles: roles.data.items, modules: options.data.modules } : undefined;
  const Form = access.kind === 'roles' ? MemberRolesForm : MemberModulesForm;

  return (
    <Modal
      open
      onOpenChange={(open) => !open && onClose()}
      title={TITLES[access.kind]}
      description={access.member.name}
    >
      <AsyncContent
        data={data}
        error={roles.error ?? options.error}
        onRetry={() => {
          void roles.refetch();
          void options.refetch();
        }}
        loadingLabel="Loading roles…"
      >
        {(loaded) => <Form {...loaded} member={access.member} onSaved={onClose} />}
      </AsyncContent>
    </Modal>
  );
}
