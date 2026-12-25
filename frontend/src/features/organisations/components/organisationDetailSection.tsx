'use client';

import { Building2Icon, GiftIcon, PauseIcon, PencilIcon, PlayIcon, Trash2Icon } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { Modal } from '@/components/modal';
import { PageHeader } from '@/components/pageHeader';
import { getInitials, Initials } from '@/components/initials';
import { Panel } from '@/components/panel';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { formatDay } from '@/lib/formatDate';
import { usePagination } from '@/lib/hooks/usePagination';
import { ApiError } from '@/lib/api/errors';
import { notify } from '@/lib/notify';

import { useOrganisation } from '../api/hooks/useOrganisation';
import { useRemoveOrganisation } from '../api/hooks/useRemoveOrganisation';
import { useRenewOrganisationInvite } from '../api/hooks/useRenewOrganisationInvite';
import { ORGANISATION_TABS, organisationDetailSearchParams, type OrganisationTab } from '../searchParams';
import { STATUS_DISPLAY } from '../status';
import type { OrganisationDetail, OwnerInviteLink } from '../types';
import { CreditsSection } from './creditsSection';
import { EditOrganisationForm } from './editOrganisationForm';
import { InviteResultModal } from './inviteResultModal';
import { OrganisationActionDialogs } from './organisationActionDialogs';
import { OrganisationDetailSkeleton } from './organisationDetailSkeleton';
import { MembersSection, ModulesPanel } from './organisationAccess';
import { CompanyPanel, OrganisationStats, OwnerPanel, RelatedLinks, StatusHistory } from './organisationInfo';
import { OrganisationModulesForm } from './organisationModulesForm';
import { TransferOwnershipForm } from './transferOwnershipForm';

const LIST_PATH = '/admin/organisations';
const TAB_LABELS: Record<OrganisationTab, string> = {
  overview: 'Overview',
  members: 'Members',
  modules: 'Modules',
  credits: 'Credits',
  history: 'History',
};

const BACK = { href: LIST_PATH, label: 'Back to organisations' };

type Dialog =
  'edit' | 'activate' | 'deactivate' | 'delete' | 'renew' | 'cancel' | 'transfer' | 'modules' | 'plan' | null;

/** 404, or 422 for an address that is not an ID. Asking again cannot help. */
const isMissing = (error: Error | null) => error instanceof ApiError && (error.status === 404 || error.status === 422);

export function OrganisationDetailSection({ organisationId }: { organisationId: string }) {
  const { data, error, refetch } = useOrganisation(organisationId);

  if (isMissing(error)) {
    return (
      <EmptyState
        icon={<Building2Icon />}
        title="Organisation not found"
        description="It may have been deleted."
        actions={<TextLink href={LIST_PATH}>Back to organisations</TextLink>}
      />
    );
  }

  if (data) return <Detail organisation={data} />;
  if (!error) return <OrganisationDetailSkeleton />;

  return (
    <>
      <PageHeader title="Organisation" backLink={BACK} />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()}>
        {() => null}
      </AsyncContent>
    </>
  );
}

function Detail({ organisation }: { organisation: OrganisationDetail }) {
  const router = useRouter();
  const [{ tab }, setParams] = useQueryStates(organisationDetailSearchParams);
  const { resetPage } = usePagination();
  const [dialog, setDialog] = useState<Dialog>(null);
  const [renewed, setRenewed] = useState<OwnerInviteLink | null>(null);
  const renewInvite = useRenewOrganisationInvite();
  const removeOrganisation = useRemoveOrganisation();

  const { id, name, status, members, modules } = organisation;
  const candidates = members.filter((member) => !member.is_owner && member.status === 'active');

  const close = () => setDialog(null);
  const closeOn = (open: boolean) => !open && close();
  const done = (message: string) => () => {
    notify.success(message);
    close();
  };
  const leave = (message: string) => () => {
    notify.success(message);
    router.replace(LIST_PATH);
  };

  // 404 and 409: it changed elsewhere, so asking again cannot work. Other failures can be retried.
  const fail = (failure: Error) => {
    notify.danger(failure.message);
    if (failure instanceof ApiError && (failure.status === 404 || failure.status === 409)) close();
  };

  return (
    <>
      <TextLink href={LIST_PATH} className="-mb-4 self-start">
        {BACK.label}
      </TextLink>

      <Panel as="div" className="flex-row flex-wrap items-center justify-between">
        <div className="flex min-w-0 items-center gap-4">
          <Initials className="size-14 text-lg">{getInitials(name)}</Initials>
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="min-w-0 wrap-break-word">{name}</h1>
              <Badge variant={STATUS_DISPLAY[status].variant}>{STATUS_DISPLAY[status].label}</Badge>
            </div>
            <p className="wrap-break-word text-muted-foreground">
              {[
                organisation.industry,
                organisation.join_method === 'request' ? 'Registered' : 'Invited by you',
                `since ${formatDay(organisation.created_at)}`,
              ]
                .filter(Boolean)
                .join(' · ')}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button type="button" onClick={() => setDialog('plan')}>
            <GiftIcon aria-hidden />
            Give a plan
          </Button>
          <Button type="button" variant="outline" onClick={() => setDialog('edit')}>
            <PencilIcon aria-hidden />
            Edit details
          </Button>
          {status === 'inactive' && (
            <Button type="button" variant="outline" onClick={() => setDialog('activate')}>
              <PlayIcon aria-hidden />
              Activate
            </Button>
          )}
          {status === 'active' && (
            <Button type="button" variant="outline" onClick={() => setDialog('deactivate')}>
              <PauseIcon aria-hidden />
              Deactivate
            </Button>
          )}
          {/* For an invited one, cancelling the invite in the owner panel is the same action. */}
          {status !== 'invited' && (
            <Button type="button" variant="outline-destructive" onClick={() => setDialog('delete')}>
              <Trash2Icon aria-hidden />
              Delete
            </Button>
          )}
        </div>
      </Panel>

      <OrganisationStats organisation={organisation} />

      <Tabs
        value={tab}
        onValueChange={(value) => {
          void setParams({ tab: ORGANISATION_TABS.find((item) => item === value) ?? null });
          // The page number belongs to the credit history, not to the next tab.
          resetPage();
        }}
        className="gap-6"
      >
        <TabsList
          variant="line"
          aria-label="Organisation sections"
          className="w-full justify-start gap-2 overflow-x-auto border-b p-0 group-data-horizontal/tabs:h-auto"
        >
          {ORGANISATION_TABS.map((value) => (
            <TabsTrigger
              key={value}
              value={value}
              className="h-11 flex-none px-4 text-base font-bold after:h-[3px] after:bg-primary group-data-horizontal/tabs:after:bottom-0 data-active:text-primary"
            >
              {TAB_LABELS[value]}
              {value === 'members' && <Badge variant="secondary">{members.length}</Badge>}
            </TabsTrigger>
          ))}
        </TabsList>

        <TabsContent value="overview" className="flex flex-col gap-4 text-base">
          <div className="grid gap-4 lg:grid-cols-2">
            <CompanyPanel organisation={organisation} />
            <OwnerPanel
              organisation={organisation}
              onRenewInvite={() => setDialog('renew')}
              onCancelInvite={() => setDialog('cancel')}
            />
          </div>
          <RelatedLinks organisationId={id} />
        </TabsContent>
        <TabsContent value="members" className="text-base">
          <MembersSection
            members={members}
            modules={modules}
            canTransfer={status !== 'invited'}
            transferHint={candidates.length ? undefined : 'There is no other active member to take over.'}
            onTransfer={() => setDialog('transfer')}
          />
        </TabsContent>
        <TabsContent value="modules" className="text-base">
          <ModulesPanel modules={modules} onChange={() => setDialog('modules')} />
        </TabsContent>
        <TabsContent value="credits" className="text-base">
          <CreditsSection organisationId={id} />
        </TabsContent>
        <TabsContent value="history" className="text-base">
          <StatusHistory events={organisation.status_history} />
        </TabsContent>
      </Tabs>

      <Modal open={dialog === 'edit'} onOpenChange={closeOn} title="Edit organisation">
        <EditOrganisationForm organisation={organisation} onUpdated={done('Organisation updated.')} />
      </Modal>

      <Modal
        open={dialog === 'transfer'}
        onOpenChange={closeOn}
        title="Transfer ownership"
        description="The member you choose becomes the one owner of this organisation."
      >
        <TransferOwnershipForm organisationId={id} members={candidates} onDone={done('Ownership transferred.')} />
      </Modal>

      <Modal
        open={dialog === 'modules'}
        onOpenChange={closeOn}
        title="Change modules"
        description="Members are affected on their next request."
        size="lg"
      >
        <OrganisationModulesForm organisationId={id} modules={modules} onDone={done('Modules saved.')} />
      </Modal>

      <OrganisationActionDialogs
        action={
          dialog === 'plan' || dialog === 'activate' || dialog === 'deactivate' || dialog === 'delete' ? dialog : null
        }
        organisation={organisation}
        onClose={close}
        onDeleted={() => router.replace(LIST_PATH)}
      />

      <ConfirmDialog
        open={dialog === 'renew'}
        onOpenChange={closeOn}
        title="Renew invite"
        description="The invited person gets a new link by email. The old link stops working."
        confirmLabel="Renew invite"
        confirmVariant="default"
        isConfirming={renewInvite.isPending}
        onConfirm={() =>
          renewInvite.mutate(id, {
            onSuccess: (link) => {
              close();
              setRenewed(link);
            },
            onError: fail,
          })
        }
      />

      <ConfirmDialog
        open={dialog === 'cancel'}
        onOpenChange={closeOn}
        title="Cancel invite"
        description={`${name} is removed and its invite link stops working. This cannot be undone.`}
        confirmLabel="Cancel invite"
        cancelLabel="Keep invite"
        isConfirming={removeOrganisation.isPending}
        onConfirm={() => removeOrganisation.mutate(id, { onSuccess: leave('Invite cancelled.'), onError: fail })}
      />

      <InviteResultModal
        result={renewed && { invite: renewed, recipient: organisation.invited_email ?? `the admin of ${name}` }}
        onClose={() => setRenewed(null)}
      />
    </>
  );
}
