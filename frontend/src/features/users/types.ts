import type { Paged } from '@/lib/pagination';

export type RoleSummary = { id: string; name: string };

/** `MemberRead` in the backend. `id` is the membership ID, which the member calls take. */
export type Member = {
  id: string;
  user_id: string;
  name: string;
  email: string;
  status: 'active' | 'inactive';
  is_owner: boolean;
  roles: RoleSummary[];
  /** Modules switched off for this person, although a role allows them. */
  disabled_modules: string[];
  joined_at: string;
};

export type MemberPage = Paged<Member>;

export type Role = {
  id: string;
  name: string;
  description: string | null;
  /** A built-in role. Only a label: it can be changed and deleted like the others. */
  is_system: boolean;
  /** `module.action` */
  permissions: string[];
  member_count: number;
};

export const INVITE_STATUSES = ['pending', 'expired', 'accepted', 'cancelled'] as const;
export type InviteStatus = (typeof INVITE_STATUSES)[number];

export type Invite = {
  id: string;
  email: string;
  role: RoleSummary;
  status: InviteStatus;
  invited_by_name: string | null;
  expires_at: string;
};

export type InvitePage = Paged<Invite>;

/** Answer of creating or renewing an invite. The link is shown only here: the backend does not keep it. */
export type InviteLink = { invite_id: string; invite_link: string; expires_at: string; email_sent: boolean };

export type PermissionOption = {
  code: string;
  description: string | null;
  /** False when you do not have it yourself. */
  can_give: boolean;
};

/** One module that is on for the organisation, with the actions that exist in it. */
export type ModuleOption = { code: string; name: string; permissions: PermissionOption[] };
