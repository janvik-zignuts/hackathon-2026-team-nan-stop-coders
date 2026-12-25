'use client';

import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { ApiError } from '@/lib/api/errors';
import { notify } from '@/lib/notify';

import { useActivateOrganisation } from '../api/hooks/useActivateOrganisation';
import type { PlanGiven } from '../types';
import { DeactivateForm } from './deactivateForm';
import { DeleteOrganisationForm } from './deleteOrganisationForm';
import { GivePlanForm } from './givePlanForm';
import { PlanGivenView } from './planGivenView';

export type OrganisationAction = 'plan' | 'activate' | 'deactivate' | 'delete';

type OrganisationActionDialogsProps = {
  /** The open pop-up, or null. */
  action: OrganisationAction | null;
  /** The one it acts on. Kept while the pop-up closes. */
  organisation: { id: string; name: string } | null;
  onClose: () => void;
  onDeleted?: () => void;
};

/** The pop-ups that change an organisation, shared by the list and the details page. */
export function OrganisationActionDialogs({
  action,
  organisation,
  onClose,
  onDeleted,
}: OrganisationActionDialogsProps) {
  const [given, setGiven] = useState<PlanGiven | null>(null);
  const activate = useActivateOrganisation();
  const name = organisation?.name ?? 'this organisation';

  const close = () => {
    setGiven(null);
    onClose();
  };
  const closeOn = (open: boolean) => !open && close();
  const done = (message: string) => () => {
    notify.success(message);
    close();
  };

  return (
    <>
      <Modal
        open={action === 'plan'}
        onOpenChange={closeOn}
        title={given ? 'Plan given' : 'Give a plan'}
        description={given ? undefined : `A new plan adds credits to ${name}. The ones that are left stay.`}
        size={given ? 'md' : 'lg'}
      >
        {given ? (
          <PlanGivenView given={given} onDone={close} />
        ) : (
          organisation && <GivePlanForm organisationId={organisation.id} onGiven={setGiven} />
        )}
      </Modal>

      <Modal
        open={action === 'deactivate'}
        onOpenChange={closeOn}
        title="Deactivate organisation"
        description={`Everyone in ${name} is logged out at once.`}
      >
        {organisation && <DeactivateForm organisationId={organisation.id} onDone={done('Organisation deactivated.')} />}
      </Modal>

      <Modal
        open={action === 'delete'}
        onOpenChange={closeOn}
        title="Delete organisation"
        description={`Everyone is logged out and removed from ${name}, and its open invites and unpaid orders are cancelled. People keep their accounts. This cannot be undone.`}
      >
        {organisation && (
          <DeleteOrganisationForm
            organisation={organisation}
            onDone={() => {
              done('Organisation deleted.')();
              onDeleted?.();
            }}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={action === 'activate'}
        onOpenChange={closeOn}
        title="Activate organisation"
        description={`The members of ${name} can use it again.`}
        confirmLabel="Activate"
        confirmVariant="default"
        isConfirming={activate.isPending}
        onConfirm={() =>
          organisation &&
          activate.mutate(organisation.id, {
            onSuccess: done('Organisation activated.'),
            onError: (failure) => {
              notify.danger(failure.message);
              // It changed elsewhere, so asking again cannot work.
              if (failure instanceof ApiError && (failure.status === 404 || failure.status === 409)) close();
            },
          })
        }
      />
    </>
  );
}
