'use client';

import { PlusIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { usePagination } from '@/lib/hooks/usePagination';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { teamSearchParams, TEAM_TABS, type TeamTab } from '../searchParams';
import { InviteMemberModal } from './inviteMemberModal';
import { InvitesSection } from './invitesSection';
import { InviteStatusFilter } from './inviteStatusFilter';
import { MembersSection } from './membersSection';
import { RoleModal, type RoleDialog } from './roleModal';
import { RolesSection } from './rolesSection';

const TAB_LABELS: Record<TeamTab, string> = { members: 'Members', invites: 'Invites', roles: 'Roles' };

export function TeamSection() {
  const [{ tab }, setParams] = useQueryStates(teamSearchParams);
  const { resetPage } = usePagination();
  const { can } = usePermissions();
  const [isInviting, setIsInviting] = useState(false);
  const [roleDialog, setRoleDialog] = useState<RoleDialog | null>(null);

  const changeTab = (next: TeamTab) => {
    void setParams({ tab: next, status: null });
    // The page number belongs to the list that was left.
    resetPage();
  };

  return (
    <>
      <PageHeader
        title="Team & roles"
        description="Invite people and choose what each of them can do."
        actions={
          tab === 'roles'
            ? can('team.manage_roles') && (
                <Button type="button" onClick={() => setRoleDialog({ kind: 'create' })}>
                  <PlusIcon aria-hidden />
                  Create role
                </Button>
              )
            : can('team.invite') && (
                <Button type="button" onClick={() => setIsInviting(true)}>
                  <PlusIcon aria-hidden />
                  Invite member
                </Button>
              )
        }
      />

      <Tabs value={tab} onValueChange={(next: TeamTab) => changeTab(next)} className="gap-5">
        <div className="flex flex-wrap items-center gap-3">
          <TabsList aria-label="Team" className="h-auto! w-full sm:w-fit">
            {TEAM_TABS.map((value) => (
              <TabsTrigger key={value} value={value} className="min-h-10 px-5 text-base font-bold">
                {TAB_LABELS[value]}
              </TabsTrigger>
            ))}
          </TabsList>
          {tab === 'invites' && <InviteStatusFilter />}
        </div>
        <TabsContent value="members" className="flex flex-col gap-4 text-base">
          <MembersSection />
        </TabsContent>
        <TabsContent value="invites" className="flex flex-col gap-4 text-base">
          <InvitesSection />
        </TabsContent>
        <TabsContent value="roles" className="flex flex-col gap-4 text-base">
          <RolesSection onOpen={setRoleDialog} />
        </TabsContent>
      </Tabs>

      {isInviting && <InviteMemberModal onClose={() => setIsInviting(false)} />}
      {roleDialog && <RoleModal dialog={roleDialog} onClose={() => setRoleDialog(null)} />}
    </>
  );
}
